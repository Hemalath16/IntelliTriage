
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowRight,
  CalendarDays,
  ClipboardList,
  FileText,
  RefreshCw,
  ShieldCheck,
  UserRound,
  Users,
  AlertCircle,
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./NurseDashboard.css";

// ---------------------------------------------
// NURSE DASHBOARD NAVIGATION
// ---------------------------------------------

const MENU_ITEMS = [
  { name: "Overview", icon: Activity },
  {
    name: "Patients",
    icon: Users,
    path: "/registered-patients",
  },
  {
    name: "Create Visit",
    icon: CalendarDays,
    path: "/create-visit",
  },
  {
    name: "Medical History",
    icon: FileText,
    path: "/medical-history",
  },
  {
    name: "Assessment History",
    icon: ClipboardList,
    path: "/assessment-history",
  },
];

// ---------------------------------------------
// HELPERS
// ---------------------------------------------

function getPatientName(patient) {
  return (
    `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() ||
    "Patient name unavailable"
  );
}

function formatDate(value) {
  if (!value) return "Date not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Date not recorded";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// ---------------------------------------------
// STATISTICS CARD
// ---------------------------------------------

function MetricCard({ icon: Icon, title, value, detail, tone }) {
  return (
    <article className={`nurse-metric-card ${tone}`}>
      <span className="nurse-metric-icon">
        <Icon size={22} />
      </span>

      <div className="nurse-metric-copy">
        <span>{title}</span>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </article>
  );
}

// ---------------------------------------------
// QUICK ACTION CARD
// ---------------------------------------------

function ActionCard({ icon: Icon, title, description, onClick }) {
  return (
    <button
      type="button"
      className="nurse-action-card"
      onClick={onClick}
    >
      <span className="nurse-action-icon">
        <Icon size={21} />
      </span>

      <strong>{title}</strong>

      <p>{description}</p>

      <em>
        Open module <ArrowRight size={15} />
      </em>
    </button>
  );
}

// ---------------------------------------------
// MAIN DASHBOARD
// ---------------------------------------------

export default function NurseDashboard({
  staffName = "Nurse",
}) {
  const navigate = useNavigate();

  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // -------------------------------------------
  // FETCH ACTUAL BACKEND DATA
  // -------------------------------------------

  const loadDashboard = useCallback(async () => {
    const token = sessionStorage.getItem(
      "intellitriage_access_token"
    );

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    try {
      const [patientResponse, visitResponse] =
        await Promise.all([
          apiRequest("/api/nurse/patients", {
            accessToken: token,
          }),

          apiRequest("/api/nurse/visits", {
            accessToken: token,
          }),
        ]);

      setError("");
      setPatients(
        Array.isArray(patientResponse?.patients)
          ? patientResponse.patients
          : []
      );

      setVisits(
        Array.isArray(visitResponse?.visits)
          ? visitResponse.visits
          : []
      );
    } catch (err) {
      console.error("Nurse dashboard error:", err);

      if (err?.status === 401 || err?.status === 403) {
        sessionStorage.removeItem(
          "intellitriage_access_token"
        );

        sessionStorage.removeItem(
          "intellitriage_refresh_token"
        );

        sessionStorage.removeItem(
          "intellitriage_staff"
        );

        navigate("/login", { replace: true });
        return;
      }

      setError(
        err?.message ||
          "Unable to retrieve dashboard information."
      );

      setPatients([]);
      setVisits([]);
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  // -------------------------------------------
  // INITIAL LOAD
  // -------------------------------------------

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      loadDashboard();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [loadDashboard]);

  // -------------------------------------------
  // DASHBOARD STATISTICS
  // -------------------------------------------

  const todayVisits = visits.filter((visit) => {
    const dateValue = visit.visit_date || visit.created_at;

    if (!dateValue) return false;

    const visitDate = new Date(dateValue);

    return (
      !Number.isNaN(visitDate.getTime()) &&
      visitDate.toDateString() === new Date().toDateString()
    );
  }).length;

  const uniquePatientsWithVisits = new Set(
    visits.map((visit) => visit.patient_id).filter(Boolean)
  ).size;

  // -------------------------------------------
  // PATIENT LOOKUP
  // -------------------------------------------

  const patientMap = new Map(
    patients.map((patient) => [
      patient.id,
      patient,
    ])
  );

  // -------------------------------------------
  // QUICK ACTIONS
  // -------------------------------------------

  const quickActions = [
    {
      icon: Users,
      title: "Patient records",
      description:
        "View registered patients and access their information.",
      path: "/registered-patients",
    },
    {
      icon: CalendarDays,
      title: "Create a visit",
      description:
        "Create a new clinical visit for a registered patient.",
      path: "/create-visit",
    },
    {
      icon: FileText,
      title: "Medical history",
      description:
        "Access patient medical history records.",
      path: "/medical-history",
    },
    {
      icon: ClipboardList,
      title: "Assessment history",
      description:
        "Review previously recorded clinical assessments.",
      path: "/assessment-history",
    },
  ];

  // -------------------------------------------
  // OPEN EXISTING VISIT
  // -------------------------------------------

  const openVisit = (visit) => {
    const patient = patientMap.get(visit.patient_id);

    if (!patient || !visit.id) {
      setError(
        "Patient information is unavailable for this visit."
      );
      return;
    }

    navigate("/symptom-assessment", {
      state: {
        patient,
        visit_id: visit.id,
        visit,
      },
    });
  };

  // -------------------------------------------
  // RENDER
  // -------------------------------------------

  return (
    <DashboardLayout
      role="Nurse"
      staffName={staffName}
      menuItems={MENU_ITEMS}
    >
      <div className="nurse-home">

        {/* WELCOME */}

        <header className="nurse-hero">
          <div>
            <span className="nurse-eyebrow">
              NURSING / PATIENT CARE WORKSPACE
            </span>

            <h1>Welcome back, {staffName}</h1>

            <p>
              Manage registered patients, create visits
              and access patient clinical records.
            </p>
          </div>

          <button
            type="button"
            className="nurse-refresh-button"
            onClick={loadDashboard}
            disabled={loading}
          >
            <RefreshCw
              size={17}
              className={loading ? "nurse-spin" : ""}
            />

            {loading ? "Refreshing..." : "Refresh dashboard"}
          </button>
        </header>

        {/* ERROR */}

        {error && (
          <div className="nurse-alert" role="alert">
            <AlertCircle size={19} />

            <span>{error}</span>

            <button
              type="button"
              onClick={loadDashboard}
              disabled={loading}
            >
              Retry
            </button>
          </div>
        )}

        {/* STATISTICS */}

        <section
          className="nurse-metrics"
          aria-label="Nurse dashboard statistics"
        >
          <MetricCard
            icon={Users}
            title="Registered patients"
            value={loading ? "—" : patients.length}
            detail="Total patient records"
            tone="teal"
          />

          <MetricCard
            icon={ClipboardList}
            title="Total visits"
            value={loading ? "—" : visits.length}
            detail="Created patient visits"
            tone="blue"
          />

          <MetricCard
            icon={CalendarDays}
            title="Today's visits"
            value={loading ? "—" : todayVisits}
            detail="Visits recorded today"
            tone="orange"
          />

          <MetricCard
            icon={UserRound}
            title="Patients with visits"
            value={loading ? "—" : uniquePatientsWithVisits}
            detail="Patients with visit records"
            tone="purple"
          />
        </section>

        {/* QUICK ACTIONS */}

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div>
              <span>WORKSPACE</span>
              <h2>Quick actions</h2>
              <p>
                Manage patients and their visit records.
              </p>
            </div>
          </div>

          <div className="nurse-actions-grid">
            {quickActions.map((action) => (
              <ActionCard
                key={action.title}
                icon={action.icon}
                title={action.title}
                description={action.description}
                onClick={() => navigate(action.path)}
              />
            ))}
          </div>
        </section>

        {/* PATIENT VISIT WORKFLOW */}

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div>
              <span>PATIENT CARE WORKFLOW</span>

              <h2>Patient visit management</h2>

              <p>
                All clinical activities are managed
                through individual patient visits.
              </p>
            </div>
          </div>

          <div className="nurse-clinical-grid">

            <article>
              <span className="nurse-feature-icon">
                <CalendarDays size={22} />
              </span>

              <span className="nurse-status-badge available">
                Available
              </span>

              <h3>Create patient visit</h3>

              <p>
                Select a registered patient and create
                a unique visit record. Clinical information
                will be connected to that visit.
              </p>

              <button
                type="button"
                onClick={() => navigate("/create-visit")}
              >
                Open created visits
                <ArrowRight size={15} />
              </button>
            </article>

            <article>
              <span className="nurse-feature-icon">
                <StethoscopeIcon />
              </span>

              <span className="nurse-status-badge available">
                Visit-based workflow
              </span>

              <h3>Clinical assessment</h3>

              <p>
                Symptom assessment, vital signs and
                clinical review are accessed through
                the selected patient's visit.
              </p>

              <button
                type="button"
                onClick={() => navigate("/create-visit")}
              >
                View patient visits
                <ArrowRight size={15} />
              </button>
            </article>

            <article>
              <span className="nurse-feature-icon">
                <ShieldCheck size={22} />
              </span>

              <span className="nurse-status-badge pending">
                Clinical oversight
              </span>

              <h3>Clinical review</h3>

              <p>
                Clinical review remains part of the
                patient-specific assessment workflow.
                It is not removed from IntelliTriage.
              </p>

              <button
                type="button"
                onClick={() => navigate("/create-visit")}
              >
                Select patient visit
                <ArrowRight size={15} />
              </button>
            </article>

          </div>
        </section>

        {/* RECENT CREATED VISITS */}

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div>
              <span>RECENT ACTIVITY</span>

              <h2>Recent patient visits</h2>

              <p>
                Latest visits retrieved from the backend.
              </p>
            </div>

            <button
              type="button"
              className="nurse-secondary-button"
              onClick={() => navigate("/create-visit")}
            >
              All visits
              <ArrowRight size={15} />
            </button>
          </div>

          {loading ? (
            <div className="nurse-empty">
              Loading patient visits...
            </div>
          ) : visits.length === 0 ? (
            <div className="nurse-empty">
              <ClipboardList size={28} />

              <strong>No visits created yet</strong>

              <span>
                Create a visit to start the patient
                clinical workflow.
              </span>

              <button
                type="button"
                onClick={() => navigate("/create-visit")}
              >
                Create New Visit
              </button>
            </div>
          ) : (
            <div className="nurse-visits">
              {visits.slice(0, 5).map((visit) => {
                const patient = patientMap.get(
                  visit.patient_id
                );

                return (
                  <article key={visit.id}>
                    <span className="nurse-visit-avatar">
                      <UserRound size={21} />
                    </span>

                    <div className="nurse-visit-copy">
                      <strong>
                        {getPatientName(patient)}
                      </strong>

                      <small>
                        {patient?.patient_code ||
                          "Patient code unavailable"}
                      </small>

                      <p>
                        {visit.chief_complaint ||
                          "No chief complaint recorded"}
                      </p>
                    </div>

                    <div className="nurse-visit-actions">
                      <time>
                        {formatDate(
                          visit.visit_date || visit.created_at
                        )}
                      </time>

                      <button
                        type="button"
                        onClick={() => openVisit(visit)}
                        disabled={!patient}
                      >
                        Open visit
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        {/* CLINICAL SAFETY */}

        <aside className="nurse-safety">
          <ShieldCheck size={21} />

          <div>
            <strong>Clinical safety and escalation</strong>

            <p>
              IntelliTriage supports clinical decision-making
              and does not replace professional judgement.
              Emergency escalation must not be delayed.
              Clinical review and triage-support outputs
              require appropriate clinical oversight.
            </p>
          </div>
        </aside>

      </div>
    </DashboardLayout>
  );
}

// Small icon wrapper
function StethoscopeIcon() {
  return <Activity size={22} />;
}
