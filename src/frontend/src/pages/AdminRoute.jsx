import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { apiRequest } from "../services/api";

export default function AdminRoute({ children }) {
  const [state, setState] = useState(() => sessionStorage.getItem("intellitriage_access_token") ? "checking" : "unauthenticated");

  useEffect(() => {
    let active = true;
    const token = sessionStorage.getItem("intellitriage_access_token");

    if (!token) { return () => { active = false; }; }

    apiRequest("/api/auth/me", { accessToken: token })
      .then((result) => {
        if (!active) return;
        const role = String(result?.staff?.role || "").toLowerCase();
        if (result?.staff?.approval_status === "approved" && role === "admin") {
          setState("authorized");
        } else {
          setState("forbidden");
        }
      })
      .catch((error) => {
        if (!active) return;
        if (error.status === 401 || error.status === 403) {
          sessionStorage.removeItem("intellitriage_access_token");
          sessionStorage.removeItem("intellitriage_refresh_token");
          sessionStorage.removeItem("intellitriage_staff");
          setState("unauthenticated");
        } else {
          setState("error");
        }
      });

    return () => { active = false; };
  }, []);

  if (state === "checking") {
    return <div className="admin-route-loading">Verifying administrator access...</div>;
  }
  if (state === "unauthenticated") return <Navigate to="/login" replace />;
  if (state === "forbidden") return <Navigate to="/dashboard" replace />;
  if (state === "error") {
    return <div className="admin-route-loading" role="alert">
      Unable to verify administrator access. Refresh the page or sign in again.
    </div>;
  }
  return children;
}
