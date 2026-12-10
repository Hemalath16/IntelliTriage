
import {
  useCallback,
  useEffect,
  useMemo,
  useState
} from "react";

import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowDownToLine,
  RefreshCw,
  Search,
  ShieldCheck,
  UserCheck,
  UserPlus,
  X
} from "lucide-react";

import DashboardLayout from "./dashboards/DashboardLayout";

import { apiRequest } from "../services/api";

import "./AdminActivity.css";


const menu = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Staff Management", icon: UserCheck, path: "/staff-management" },
  { name: "Registered Patients", icon: Activity, path: "/registered-patients" },
  { name: "Manage Roles", icon: ShieldCheck, path: "/manage-roles" },
  { name: "System Activity", icon: Activity, path: "/admin/activity" }
];


function formatDate(value) {
  if (!value) return "Date unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Date unavailable";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });
}


export default function AdminActivity() {
  const navigate = useNavigate();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [items, setItems] = useState([]);

  const [search, setSearch] = useState("");
  const [action, setAction] = useState("all");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");


  const load = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await apiRequest(
        "/api/admin/activity?limit=100",
        { accessToken: token }
      );

      setItems(result.activities || []);

    } catch (err) {
      setItems([]);

      setError(
        err.message || "Unable to retrieve system activity."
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
    const timeoutId = setTimeout(() => {
      void load();
    }, 0);

    return () => clearTimeout(timeoutId);
  }, [load]);


  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();

    return items.filter(item => {
      const searchable = [
        item.summary,
        item.action,
        item.target_type,
        item.actor?.full_name,
        item.actor?.staff_code,
        item.actor?.role
      ].join(" ").toLowerCase();

      const matchesSearch = searchable.includes(query);

      const matchesAction =
        action === "all" || item.action === action;

      return matchesSearch && matchesAction;
    });
  }, [items, search, action]);


  const registrations = items.filter(
    item => item.action === "STAFF_REGISTERED"
  ).length;

  const approvals = items.filter(
    item => item.action === "STAFF_APPROVED"
  ).length;


  const exportCSV = () => {
    const rows = [
      [
        "Date",
        "Action",
        "Actor",
        "Staff Code",
        "Role",
        "Summary"
      ],

      ...filtered.map(item => [
        item.created_at || "",
        item.action || "",
        item.actor?.full_name || "",
        item.actor?.staff_code || "",
        item.actor?.role || "",
        item.summary || ""
      ])
    ];

    const escapeCSV = value =>
      `"${String(value ?? "").replace(/"/g, '""')}"`;

    const csv = [
      ...rows.map(row => row.map(escapeCSV).join(","))
    ].join("\r\n");

    const blob = new Blob(
      ["\uFEFF" + csv],
      { type: "text/csv;charset=utf-8;" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download = "intellitriage_admin_activity.csv";

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);
  };


  return (
    <DashboardLayout
      role="Administrator"
      menuItems={menu}
    >
      <div className="admin-activity-page">

        {/* PAGE HEADER */}

        <div className="admin-activity-heading">
          <div>
            <span>ADMINISTRATION / AUDIT TRAIL</span>

            <h1>System Activity</h1>

            <p>
              Review recorded staff registrations and approval actions.
            </p>
          </div>

          <div className="admin-activity-actions">
            <button
              type="button"
              onClick={load}
              disabled={loading}
            >
              <RefreshCw size={16} />
              {loading ? "Refreshing..." : "Refresh"}
            </button>

            <button
              type="button"
              onClick={exportCSV}
              disabled={!filtered.length}
            >
              <ArrowDownToLine size={16} />
              Export CSV
            </button>
          </div>
        </div>


        {/* INFORMATION */}

        <div className="admin-activity-notice">
          <ShieldCheck size={18} />

          <p>
            This audit view records staff registration and approval
            events after the audit migration and backend logging
            integration are installed. It does not reconstruct
            historical activity.
          </p>
        </div>


        {/* SUMMARY */}

        <section className="admin-activity-summary">
          <div>
            <span>
              <Activity size={18} />
              Recorded events
            </span>

            <strong>{items.length}</strong>
          </div>

          <div>
            <span>
              <UserPlus size={18} />
              Registrations
            </span>

            <strong>{registrations}</strong>
          </div>

          <div>
            <span>
              <UserCheck size={18} />
              Approvals
            </span>

            <strong>{approvals}</strong>
          </div>
        </section>


        {/* ACTIVITY PANEL */}

        <section className="admin-activity-panel">

          <div className="admin-activity-filter-row">
            <label>
              <Search size={17} />

              <input
                type="search"
                value={search}
                onChange={event => setSearch(event.target.value)}
                placeholder="Search event, staff or staff code..."
                aria-label="Search system activity"
              />

              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear activity search"
                >
                  <X size={15} />
                </button>
              )}
            </label>

            <select
              value={action}
              onChange={event => setAction(event.target.value)}
              aria-label="Filter activity type"
            >
              <option value="all">All activity types</option>
              <option value="STAFF_REGISTERED">
                Staff registrations
              </option>
              <option value="STAFF_APPROVED">
                Staff approvals
              </option>
            </select>
          </div>


          {/* LOADING */}

          {loading && (
            <div className="admin-activity-empty">
              Loading system activity...
            </div>
          )}


          {/* ERROR */}

          {!loading && error && (
            <div
              className="admin-activity-error"
              role="alert"
            >
              <strong>Unable to retrieve system activity.</strong>

              <p>{error}</p>

              <button
                type="button"
                onClick={load}
              >
                <RefreshCw size={15} />
                Try Again
              </button>
            </div>
          )}


          {/* ACTIVITY LIST */}

          {!loading && !error && filtered.length > 0 && (
            <div className="admin-activity-list">
              {filtered.map(item => (
                <article
                  className="admin-activity-item"
                  key={item.id}
                >
                  <span className="admin-activity-icon">
                    <Activity size={18} />
                  </span>

                  <div className="admin-activity-copy">
                    <strong>{item.summary}</strong>

                    <span>
                      {item.actor?.full_name || "System account"}

                      {item.actor?.staff_code
                        ? ` · ${item.actor.staff_code}`
                        : ""}
                    </span>
                  </div>

                  <div className="admin-activity-meta">
                    <b>
                      {String(item.action || "EVENT")
                        .replaceAll("_", " ")}
                    </b>

                    <time>
                      {formatDate(item.created_at)}
                    </time>
                  </div>
                </article>
              ))}
            </div>
          )}


          {/* EMPTY */}

          {!loading && !error && filtered.length === 0 && (
            <div className="admin-activity-empty">
              {items.length === 0
                ? "No activity has been recorded yet. New staff registration and approval events will appear here."
                : "No matching activity records. Try changing the search or activity filter."}
            </div>
          )}

        </section>
      </div>
    </DashboardLayout>
  );
}
