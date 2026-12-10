
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowRight,
  ClipboardList,
  HeartPulse,
  RefreshCw,
  Search,
  ShieldCheck,
  Stethoscope,
  Users,
  UserRound
} from "lucide-react";

import { apiRequest } from "../services/api";
import DashboardLayout from "./dashboards/DashboardLayout";
import "./ManageRoles.css";


const ROLE_DEFINITIONS = [
  {
    name: "Administrator",
    key: "admin",
    icon: ShieldCheck,
    description: "Oversees staff access, approvals and administrative functions.",
    access: [
      "Staff Management",
      "Registered Patients",
      "Manage Roles",
      "System Activity"
    ],
    note: "Administrative access is verified through protected backend endpoints."
  },
  {
    name: "Doctor",
    key: "doctor",
    icon: Stethoscope,
    description: "Reviews patient assessments and supports clinical decision-making.",
    access: [
      "Patient Records",
      "Visits",
      "Symptoms",
      "Vital Signs",
      "Assessment History",
      "Doctor Review"
    ],
    note: "Clinical decisions remain subject to qualified healthcare professional review."
  },
  {
    name: "Nurse",
    key: "nurse",
    icon: HeartPulse,
    description: "Collects patient observations and records clinical information.",
    access: [
      "Patient Records",
      "Visits",
      "Symptoms",
      "Vital Signs",
      "Medical History",
      "Assessment History"
    ],
    note: "Nurse access is enforced by backend role checks."
  },
  {
    name: "Receptionist",
    key: "receptionist",
    icon: UserRound,
    description: "Registers patients and manages registration-level records.",
    access: [
      "Register Patient",
      "Registered Patients",
      "View Visits"
    ],
    note: "Receptionist access does not include clinical triage evaluation."
  }
];


const menu = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Staff Management", icon: Users, path: "/staff-management" },
  { name: "Registered Patients", icon: ClipboardList, path: "/registered-patients" },
  { name: "Manage Roles", icon: ShieldCheck, path: "/manage-roles" },
  { name: "System Activity", icon: Activity, path: "/admin/activity" }
];


export default function ManageRoles() {
  const navigate = useNavigate();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [search, setSearch] = useState("");
  const [overview, setOverview] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");


  const loadOverview = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await apiRequest(
        "/api/admin/overview",
        { accessToken: token }
      );

      setOverview(result.overview || null);

      const warnings = result.warnings || [];

      if (warnings.length) {
        setError(warnings.join(" "));
      }

    } catch (err) {
      setOverview(null);

      setError(
        err.message || "Unable to retrieve administrator overview."
      );

      if (err.status === 401 || err.status === 403) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");

        navigate("/login", { replace: true });
      }

    } finally {
      setLoading(false);
    }
  }, [token, navigate]);


  useEffect(() => {
    if (!token) {
      navigate("/login", { replace: true });
      return undefined;
    }

    let isActive = true;

    apiRequest("/api/admin/overview", { accessToken: token })
      .then((result) => {
        if (!isActive) return;

        setOverview(result.overview || null);

        const warnings = result.warnings || [];
        setError(warnings.length ? warnings.join(" ") : "");
      })
      .catch((err) => {
        if (!isActive) return;

        setOverview(null);
        setError(err.message || "Unable to retrieve administrator overview.");

        if (err.status === 401 || err.status === 403) {
          sessionStorage.removeItem("intellitriage_access_token");
          sessionStorage.removeItem("intellitriage_refresh_token");
          sessionStorage.removeItem("intellitriage_staff");
          navigate("/login", { replace: true });
        }
      })
      .finally(() => {
        if (isActive) setLoading(false);
      });

    return () => {
      isActive = false;
    };
  }, [token, navigate]);


  const filteredRoles = useMemo(() => {
    const query = search.trim().toLowerCase();

    if (!query) {
      return ROLE_DEFINITIONS;
    }

    return ROLE_DEFINITIONS.filter(role => {
      const searchable = [
        role.name,
        role.key,
        role.description,
        ...role.access
      ].join(" ").toLowerCase();

      return searchable.includes(query);
    });
  }, [search]);


  const countFor = (key) => {
    if (!overview) return "—";

    const values = {
      admin: overview.administrators,
      doctor: overview.doctors,
      nurse: overview.nurses,
      receptionist: overview.receptionists
    };

    return values[key] ?? "—";
  };


  return (
    <DashboardLayout
      role="Administrator"
      menuItems={menu}
    >
      <div className="manage-roles-page">

        {/* PAGE HEADER */}

        <div className="manage-roles-heading">
          <div>
            <span className="manage-roles-eyebrow">
              ADMINISTRATION / ACCESS CONTROL
            </span>

            <h1>Manage Roles</h1>

            <p>
              Review configured IntelliTriage roles,
              access areas and staff distribution.
            </p>
          </div>

          <button
            type="button"
            className="roles-refresh-button"
            onClick={loadOverview}
            disabled={loading}
          >
            <RefreshCw size={16} />
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>


        {/* SECURITY NOTICE */}

        <div className="manage-roles-notice">
          <ShieldCheck size={19} />

          <p>
            <strong>Role security is enforced by the backend.</strong>
            {" "}This page displays the four configured roles and their
            access overview. Role assignments continue through the existing
            registration and administrator approval workflow.
          </p>
        </div>


        {/* TOOLBAR */}

        <div className="roles-toolbar">
          <div>
            <h2>System Roles</h2>
            <p>Four configured role categories</p>
          </div>

          <label className="manage-roles-search">
            <Search size={17} />

            <input
              value={search}
              onChange={event => setSearch(event.target.value)}
              placeholder="Search roles or permissions..."
              aria-label="Search roles"
            />

            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                aria-label="Clear role search"
              >
                ×
              </button>
            )}
          </label>
        </div>


        {/* ERROR MESSAGE */}

        {error && (
          <div className="roles-error" role="alert">
            {error}
          </div>
        )}


        {/* ROLE STATISTICS */}

        <section className="role-summary-grid">
          <div>
            <span>Total Staff</span>
            <strong>
              {loading ? "—" : overview?.total_staff ?? "—"}
            </strong>
          </div>

          <div>
            <span>Administrators</span>
            <strong>{loading ? "—" : countFor("admin")}</strong>
          </div>

          <div>
            <span>Doctors</span>
            <strong>{loading ? "—" : countFor("doctor")}</strong>
          </div>

          <div>
            <span>Nurses</span>
            <strong>{loading ? "—" : countFor("nurse")}</strong>
          </div>

          <div>
            <span>Receptionists</span>
            <strong>{loading ? "—" : countFor("receptionist")}</strong>
          </div>
        </section>


        {/* ROLE CARDS */}

        <section className="manage-roles-grid">
          {filteredRoles.map(role => {
            const Icon = role.icon;

            return (
              <article
                className="manage-role-card"
                key={role.key}
              >
                <div className="manage-role-card-header">
                  <span className="manage-role-icon">
                    <Icon size={22} />
                  </span>

                  <span className="manage-role-key">
                    {role.key}
                  </span>
                </div>

                <div className="manage-role-title-row">
                  <div>
                    <h3>{role.name}</h3>
                    <p>{role.description}</p>
                  </div>

                  <strong className="manage-role-count">
                    {loading ? "—" : countFor(role.key)}
                    <small>members</small>
                  </strong>
                </div>

                <div className="manage-role-access">
                  <h4>Access overview</h4>

                  <ul>
                    {role.access.map(item => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>

                <p className="manage-role-note">
                  {role.note}
                </p>

                <button
                  type="button"
                  className="manage-role-action"
                  onClick={() => navigate("/staff-management")}
                >
                  View staff directory
                  <ArrowRight size={15} />
                </button>
              </article>
            );
          })}

          {filteredRoles.length === 0 && (
            <div className="manage-roles-empty">
              No roles match your search.
            </div>
          )}
        </section>

      </div>
    </DashboardLayout>
  );
}
