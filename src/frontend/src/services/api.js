const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "http://127.0.0.1:5000" : "")
).replace(/\/$/, "");

let refreshInFlight = null;

function clearStoredSession() {
  if (typeof sessionStorage === "undefined") return;
  sessionStorage.removeItem("intellitriage_access_token");
  sessionStorage.removeItem("intellitriage_refresh_token");
  sessionStorage.removeItem("intellitriage_staff");
}

function toApiError(data, status) {
  const error = new Error(
    data?.error ||
    data?.message ||
    data?.details ||
    `Request failed with status ${status}`
  );
  error.status = status;
  error.data = data;
  return error;
}

async function readResponse(response) {
  const responseText = await response.text();
  if (!responseText) return null;
  try {
    return JSON.parse(responseText);
  } catch {
    return { message: responseText };
  }
}

async function sendRequest(endpoint, { method, body }, token) {
  const headers = {};
  if (body !== undefined && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method,
    headers,
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
          ? body
          : JSON.stringify(body),
  });
  const data = await readResponse(response);
  return { response, data };
}

function refreshStoredSession() {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    const refreshToken = sessionStorage.getItem("intellitriage_refresh_token");
    if (!refreshToken) {
      throw new Error("Your login session expired. Please sign in again.");
    }

    const response = await fetch(`${API_BASE_URL}/api/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    const data = await readResponse(response);

    if (!response.ok || !data?.access_token || !data?.refresh_token) {
      throw toApiError(data, response.status);
    }

    sessionStorage.setItem("intellitriage_access_token", data.access_token);
    sessionStorage.setItem("intellitriage_refresh_token", data.refresh_token);
    if (data.staff) {
      sessionStorage.setItem("intellitriage_staff", JSON.stringify(data.staff));
    }
    return data.access_token;
  })();

  const currentRefresh = refreshInFlight;
  return currentRefresh.finally(() => {
    if (refreshInFlight === currentRefresh) refreshInFlight = null;
  });
}

export async function apiRequest(
  endpoint,
  {
    method = "GET",
    body,
    accessToken,
  } = {}
) {
  if (!API_BASE_URL) {
    throw new Error(
      "The IntelliTriage API is not configured. Set VITE_API_BASE_URL to the deployed Flask API URL and rebuild the frontend."
    );
  }

  const storedAccessToken = typeof sessionStorage !== "undefined"
    ? sessionStorage.getItem("intellitriage_access_token")
    : null;
  const activeAccessToken = storedAccessToken || accessToken;
  let result = await sendRequest(endpoint, { method, body }, activeAccessToken);

  const refreshExcluded = endpoint === "/api/auth/login" || endpoint === "/api/auth/refresh";
  if (result.response.status === 401 && activeAccessToken && !refreshExcluded) {
    try {
      const refreshedAccessToken = await refreshStoredSession();
      result = await sendRequest(endpoint, { method, body }, refreshedAccessToken);
    } catch (error) {
      clearStoredSession();
      const sessionError = new Error("Your login session expired. Please sign in again.");
      sessionError.status = 401;
      sessionError.cause = error;
      throw sessionError;
    }
  }

  if (!result.response.ok) {
    throw toApiError(result.data, result.response.status);
  }
  return result.data;
}

export { API_BASE_URL };
