import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../services/api";

export default function RoleProtectedRoute({ allowedRoles, children }) {
  const navigate = useNavigate();
  const [status, setStatus] = useState("checking");
  const allowed = useMemo(() => allowedRoles.split(",").map((role) => role.trim().toLowerCase()), [allowedRoles]);

  useEffect(() => {
    let active = true;
    const token = sessionStorage.getItem("intellitriage_access_token");
    if (!token) {
      navigate("/login", { replace: true });
      return () => { active = false; };
    }

    apiRequest("/api/auth/me", { accessToken: token }).then((result) => {
      if (!active) return;
      const staff = result?.staff;
      if (!staff || staff.approval_status !== "approved") {
        throw new Error("Your account is not approved.");
      }
      sessionStorage.setItem("intellitriage_staff", JSON.stringify(staff));
      if (allowed.includes(String(staff.role || "").toLowerCase())) {
        setStatus("allowed");
      } else {
        navigate("/dashboard", {
          replace: true,
          state: { accessDeniedMessage: "Clinical assessment pages are available to authorised clinical staff only." },
        });
      }
    }).catch(() => {
      if (!active) return;
      sessionStorage.clear();
      navigate("/login", { replace: true });
    });

    return () => { active = false; };
  }, [allowed, navigate]);

  if (status !== "allowed") return <main role="status" className="route-access-check">Verifying your role…</main>;
  return children;
}
