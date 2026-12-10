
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
  CalendarDays,
  Clock3,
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


function getActionDetails(action) {
  switch (action) {
    case "STAFF_REGISTERED":
      return {
        label: "Staff Registration",
        shortLabel: "Registration",
        description: "New staff application submitted",
        icon: UserPlus,
        className: "registration"
      };

    case "STAFF_APPROVED":
      return {
        label: "Staff Approval",
        shortLabel: "Approval",
        description: "Staff account approved",
        icon: UserCheck,
        className: "approval"
      };

    default:
      return {
        label: String(action || "System Event")
          .replaceAll("_", " "),
        shortLabel: "System",
        description: "Administrative event",
        icon: Activity,
        className: "general"
      };
  }
}


function getDateValue(value) {
  if (!value) return null;

  const date = new Date(value);

  return Number.isNaN(date.getTime()) ? null : date;
}


function formatDateHeading(value) {
  const date = getDateValue(value);

  if (!date) return "Date unavailable";

  const today = new Date();
  const yesterday = new Date();

  yesterday.setDate(today.getDate() - 1);

  const sameDay = (first, second) =>
    first.getFullYear() === second.getFullYear() &&
    first.getMonth() === second.getMonth() &&
    first.getDate() === second.getDate();

  if (sameDay(date, today)) return "Today";

  if (sameDay(date, yesterday)) return "Yesterday";

  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "long",
    year: "numeric"
  });
}


function formatTimestamp(value) {
  const date = getDateValue(value);

  if (!date) return "Time unavailable";

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });
}


function formatTime(value) {
  const date = getDateValue(value);

  if (!date) return "";

  return date.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit"
  });
}


function groupActivities(records) {
  const groups = new Map();

  records.forEach(item => {
    const date = getDateValue(item.created_at);

    const key = date
      ? `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`
      : "unknown-date";

    if (!groups.has(key)) {
      groups.set(key, {
        key,
        label: formatDateHeading(item.created_at),
        records: []
      });
    }

    groups.get(key).records.push(item);
  });

  return Array.from(groups.values());
}


function ActivityCard({ item }) {
  const details = getActionDetails(item.action);
  const Icon = details.icon;

  const actorName =
    item.actor?.full_name || "System account";

  const actorRole =
    item.actor?.role || "Administrator";

  const staffCode =
    item.actor?.staff_code || null;

  return (
    <article className={`activity-event-card ${details.className}`}>

      <div className="activity-event-timeline">
        <span className="activity-event-icon">
          <Icon size={23} />
        </span>
      </div>

      <div className="activity-event-content">

        <div className="activity-event-topline">
          <span className="activity-event-category">
            {details.label}
          </span>

          <span className="activity-event-time">
            <Clock3 size={15} />
            {formatTime(item.created_at)}
          </span>
        </div>

        <h3>
          {item.summary || details.description}
        </h3>

        <div className="activity-event-details">

          <div className="activity-actor">
            <span className="activity-actor-avatar">
              {actorName.charAt(0).toUpperCase()}
            </span>

            <div>
              <strong>{actorName}</strong>

              <span>
                {actorRole}
                {staffCode ? ` · ${staffCode}` : ""}
              </span>
            </div>
          </div>

          <div className="activity-event-date">
            <CalendarDays size={16} />
            <span>{formatTimestamp(item.created_at)}</span>
          </div>

        </div>

      </div>
    </article>
  );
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


  // LOAD AUDIT RECORDS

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
        {
          accessToken: token
        }
      );

      setItems(
        Array.isArray(result.activities)
          ? result.activities
          : []
      );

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
    const timer = setTimeout(() => {
      load();
    }, 0);

    return () => clearTimeout(timer);
  }, [load]);


  // FILTER ACTIVITY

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


  // GROUP BY DATE

  const groupedActivities = useMemo(
    () => groupActivities(filtered),
    [filtered]
  );


  // COUNTS

  const registrations = items.filter(
    item => item.action === "STAFF_REGISTERED"
  ).length;

  const approvals = items.filter(
    item => item.action === "STAFF_APPROVED"
  ).length;


  // CSV EXPORT

  const exportCSV = () => {
    if (!filtered.length) return;

    const rows = [
      [
        "Date",
        "Activity Type",
        "Description",
        "Actor",
        "Staff Code",
        "Role"
      ],

      ...filtered.map(item => [
        item.created_at || "",
        item.action || "",
        item.summary || "",
        item.actor?.full_name || "System account",
        item.actor?.staff_code || "",
        item.actor?.role || ""
      ])
    ];

    const escapeCSV = value =>
      `"${String(value ?? "").replace(/"/g, '""')}"`;

    const csv = rows
      .map(row => row.map(escapeCSV).join(","))
      .join("\r\n");

    const blob = new Blob(
      ["\uFEFF" + csv],
      { type: "text/csv;charset=utf-8;" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download = "IntelliTriage_System_Activity.csv";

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

        <header className="admin-activity-heading">

          <div>
            <span className="admin-activity-eyebrow">
              ADMINISTRATION / AUDIT TRAIL
            </span>

            <h1>System Activity</h1>

            <p>
              Track staff registrations, approvals and
              administrative events.
            </p>
          </div>

          <div className="admin-activity-actions">

            <button
              type="button"
              onClick={load}
              disabled={loading}
            >
              <RefreshCw
                size={17}
                className={loading ? "activity-spin" : ""}
              />

              {loading ? "Refreshing..." : "Refresh"}
            </button>

            <button
              type="button"
              onClick={exportCSV}
              disabled={!filtered.length}
            >
              <ArrowDownToLine size={17} />
              Export CSV
            </button>

          </div>

        </header>


        {/* SUMMARY CARDS */}

        <section className="admin-activity-summary">

          <div className="activity-summary-card">
            <span className="activity-summary-icon">
              <Activity size={22} />
            </span>

            <div>
              <span>Recorded Events</span>
              <strong>{items.length}</strong>
              <small>Total audit records</small>
            </div>
          </div>


          <div className="activity-summary-card">
            <span className="activity-summary-icon registration">
              <UserPlus size={22} />
            </span>

            <div>
              <span>Registrations</span>
              <strong>{registrations}</strong>
              <small>Staff applications</small>
            </div>
          </div>


          <div className="activity-summary-card">
            <span className="activity-summary-icon approval">
              <UserCheck size={22} />
            </span>

            <div>
              <span>Approvals</span>
              <strong>{approvals}</strong>
              <small>Approved staff accounts</small>
            </div>
          </div>

        </section>


        {/* HISTORY PANEL */}

        <section className="admin-activity-panel">

          <div className="activity-history-heading">
            <div>
              <span className="admin-activity-eyebrow">
                ACTIVITY HISTORY
              </span>

              <h2>Administrative Timeline</h2>

              <p>
                {filtered.length} event
                {filtered.length === 1 ? "" : "s"} displayed
              </p>
            </div>
          </div>


          {/* SEARCH AND FILTER */}

          <div className="admin-activity-filter-row">

            <label className="activity-search">

              <Search size={19} />

              <input
                type="search"
                value={search}
                onChange={event => setSearch(event.target.value)}
                placeholder="Search event, staff name or Staff Code..."
                aria-label="Search system activity"
              />

              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear activity search"
                >
                  <X size={17} />
                </button>
              )}

            </label>


            <select
              value={action}
              onChange={event => setAction(event.target.value)}
              aria-label="Filter activity type"
            >
              <option value="all">All Activity Types</option>

              <option value="STAFF_REGISTERED">
                Staff Registrations
              </option>

              <option value="STAFF_APPROVED">
                Staff Approvals
              </option>
            </select>

          </div>


          {/* LOADING STATE */}

          {loading && (
            <div className="admin-activity-state">
              <RefreshCw size={27} className="activity-spin" />

              <strong>Loading activity history</strong>

              <span>
                Retrieving administrative events.
              </span>
            </div>
          )}


          {/* ERROR STATE */}

          {!loading && error && (
            <div className="admin-activity-error" role="alert">

              <strong>Unable to load activity history</strong>

              <p>{error}</p>

              <button
                type="button"
                onClick={load}
              >
                <RefreshCw size={16} />
                Retry
              </button>

            </div>
          )}


          {/* TIMELINE */}

          {!loading && !error && filtered.length > 0 && (

            <div className="admin-activity-timeline">

              {groupedActivities.map(group => (

                <section
                  className="activity-date-group"
                  key={group.key}
                >

                  <div className="activity-date-heading">

                    <span className="activity-date-icon">
                      <CalendarDays size={19} />
                    </span>

                    <h3>{group.label}</h3>

                    <span className="activity-date-count">
                      {group.records.length}
                      {" "}
                      {group.records.length === 1 ? "event" : "events"}
                    </span>

                  </div>


                  <div className="activity-date-events">

                    {group.records.map(item => (
                      <ActivityCard
                        key={item.id}
                        item={item}
                      />
                    ))}

                  </div>

                </section>

              ))}

            </div>

          )}


          {/* EMPTY STATE */}

          {!loading && !error && filtered.length === 0 && (

            <div className="admin-activity-state">

              <span className="activity-empty-icon">
                <Activity size={28} />
              </span>

              <strong>
                {items.length === 0
                  ? "No activity records found"
                  : "No matching events"}
              </strong>

              <span>
                {items.length === 0
                  ? "New staff registrations and approvals will appear here when recorded."
                  : "Try another search term or select a different activity type."}
              </span>

              {search && (
                <button
                  type="button"
                  className="activity-clear-button"
                  onClick={() => {
                    setSearch("");
                    setAction("all");
                  }}
                >
                  Clear filters
                </button>
              )}

            </div>

          )}

        </section>

      </div>

    </DashboardLayout>
  );
}
