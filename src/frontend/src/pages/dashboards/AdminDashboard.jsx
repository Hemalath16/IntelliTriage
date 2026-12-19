
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowRight,
  ClipboardList,
  Clock3,
  RefreshCw,
  ShieldCheck,
  Stethoscope,
  Users,
  UserCheck,
  HeartPulse
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./AdminDashboard.css";


const menu = [
  { name: "Doctor Availability", icon: ShieldCheck, path: "/admin/doctor-availability" },
  { name: "Academic Demo Mappings", icon: Stethoscope, path: "/admin/academic-demo-mappings" },
  { name: "Overview", icon: Activity },
  { name: "Staff Management", icon: Users, path: "/staff-management" },
  { name: "Registered Patients", icon: ClipboardList, path: "/registered-patients" },
  { name: "Manage Roles", icon: ShieldCheck, path: "/manage-roles" },
  { name: "System Activity", icon: Clock3, path: "/admin/activity" }
];


function Metric({ icon: Icon, label, value, accent }) {
  return (
    <div className={`admin-home-metric ${accent}`}>
      <span className="admin-home-metric-icon">
        <Icon size={21} />
      </span>

      <span className="admin-home-metric-label">
        {label}
      </span>

      <strong>
        {value ?? "—"}
      </strong>
    </div>
  );
}


export default function AdminDashboard({
  staffName = "Administrator"
}) {
  const navigate = useNavigate();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [overview, setOverview] = useState(null);
  const [activities, setActivities] = useState([]);

  const [overviewLoading, setOverviewLoading] = useState(true);
  const [activityLoading, setActivityLoading] = useState(true);

  const [overviewError, setOverviewError] = useState("");
  const [activityError, setActivityError] = useState("");

  const load = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    // Do not allow one failed request to block the other.
    const results = await Promise.allSettled([
      apiRequest("/api/admin/overview", {
        accessToken: token
      }),

      apiRequest("/api/admin/activity?limit=5", {
        accessToken: token
      })
    ]);

    // Overview response.
    if (results[0].status === "fulfilled") {
      setOverview(results[0].value.overview || null);

      const warnings = results[0].value.warnings || [];

      setOverviewError(warnings.join(" "));
    } else {
      setOverview(null);

      setOverviewError(
        results[0].reason?.message ||
        "Unable to retrieve administrator statistics."
      );
    }

    setOverviewLoading(false);

    // Activity response.
    if (results[1].status === "fulfilled") {
      setActivities(
        results[1].value.activities || []
      );
    } else {
      setActivities([]);

      setActivityError(
        results[1].reason?.message ||
        "Unable to retrieve system activity."
      );
    }

    setActivityLoading(false);

  }, [token, navigate]);


  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void load();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [load]);


  const cards = [
    {
      title: "Staff Management",
      description: "Review applications, approve new staff and view the staff directory.",
      icon: Users,
      path: "/staff-management",
      action: "Manage staff"
    },
    {
      title: "Registered Patients",
      description: "View patient registration records.",
      icon: ClipboardList,
      path: "/registered-patients",
      action: "View patients"
    },
    {
      title: "Manage Roles",
      description: "Review configured staff roles and their application access.",
      icon: ShieldCheck,
      path: "/manage-roles",
      action: "Review roles"
    },
    {
      title: "System Activity",
      description: "Review recorded staff registrations and administrator approvals.",
      icon: Activity,
      path: "/admin/activity",
      action: "View activity"
    }
  ];


  return (
    <DashboardLayout
      role="Administrator"
      staffName={staffName}
      menuItems={menu}
    >
      <div className="admin-home">

        {/* WELCOME HEADER */}

        <section className="admin-home-heading">
          <div>
            <span className="admin-home-eyebrow">
              ADMINISTRATION OVERVIEW
            </span>

            <h1>Welcome back, {staffName}</h1>

            <p>
              Monitor staff access and administrative
              activity across IntelliTriage.
            </p>
          </div>

          <button
            type="button"
            className="admin-home-refresh"
            onClick={load}
            disabled={overviewLoading || activityLoading}
          >
            <RefreshCw
              size={16}
              className={
                overviewLoading || activityLoading
                  ? "admin-refresh-spin"
                  : ""
              }
            />

            Refresh overview
          </button>
        </section>


        {/* OVERVIEW ERROR */}

        {overviewError && (
          <div className="admin-home-alert" role="alert">
            {overviewError}
          </div>
        )}


        {/* STATISTICS */}

        <section
          className="admin-home-metrics"
          aria-label="Administrator statistics"
        >
          <Metric
            icon={Users}
            label="Total staff"
            value={overviewLoading ? "—" : overview?.total_staff}
            accent="teal"
          />

          <Metric
            icon={UserCheck}
            label="Approved staff"
            value={overviewLoading ? "—" : overview?.approved_staff}
            accent="blue"
          />

          <Metric
            icon={Clock3}
            label="Pending approval"
            value={overviewLoading ? "—" : overview?.pending_staff}
            accent="orange"
          />

          <Metric
            icon={ClipboardList}
            label="Registered patients"
            value={overviewLoading ? "—" : overview?.total_patients}
            accent="purple"
          />

          <Metric
            icon={Stethoscope}
            label="Doctors"
            value={overviewLoading ? "—" : overview?.doctors}
            accent="indigo"
          />

          <Metric
            icon={HeartPulse}
            label="Nurses"
            value={overviewLoading ? "—" : overview?.nurses}
            accent="pink"
          />
        </section>


        {/* ADMIN WORKSPACE */}

        <div className="admin-home-section-title">
          <div>
            <h2>Administration workspace</h2>
            <p>Choose an area to continue.</p>
          </div>
        </div>

        <section className="admin-home-actions">
          {cards.map(card => {
            const Icon = card.icon;

            return (
              <button
                type="button"
                className="admin-home-action-card"
                key={card.title}
                onClick={() => navigate(card.path)}
              >
                <span className="admin-home-action-icon">
                  <Icon size={22} />
                </span>

                <h3>{card.title}</h3>

                <p>{card.description}</p>

                <span className="admin-home-action-link">
                  {card.action}
                  <ArrowRight size={15} />
                </span>
              </button>
            );
          })}
        </section>


        {/* RECENT SYSTEM ACTIVITY */}

        <section className="admin-home-activity">
          <div className="admin-home-section-title">
            <div>
              <h2>Recent system activity</h2>
              <p>
                Latest staff registration and approval events.
              </p>
            </div>

            <button
              type="button"
              onClick={() => navigate("/admin/activity")}
            >
              View all
              <ArrowRight size={15} />
            </button>
          </div>

          {activityLoading ? (
            <div className="admin-home-empty">
              Loading recent activity...
            </div>
          ) : activityError ? (
            <div className="admin-home-alert" role="alert">
              {activityError}

              <p>
                Dashboard statistics remain available.
                Check the audit migration to enable this section.
              </p>
            </div>
          ) : activities.length > 0 ? (
            <div className="admin-home-activity-list">
              {activities.map(item => (
                <div
                  className="admin-home-activity-row"
                  key={item.id}
                >
                  <span className="admin-activity-dot">
                    <Activity size={15} />
                  </span>

                  <div>
                    <strong>{item.summary}</strong>

                    <span>
                      {item.actor?.full_name || "System account"}
                      {" · "}
                      {String(item.action || "EVENT").replaceAll("_", " ")}
                    </span>
                  </div>

                  <time>
                    {item.created_at
                      ? new Date(item.created_at).toLocaleString()
                      : ""}
                  </time>
                </div>
              ))}
            </div>
          ) : (
            <div className="admin-home-empty">
              No activity has been recorded yet.
              New staff registrations and approvals will appear here.
            </div>
          )}
        </section>


        {/* SECURITY INFORMATION */}

        <div className="admin-home-note">
          <ShieldCheck size={18} />

          <p>
            Administrative access is verified by the backend.
            Patient information shown in the administration area
            is limited to registration details. Clinical assessment
            information remains within the clinical workflow.
          </p>
        </div>

      </div>
    </DashboardLayout>
  );
}
