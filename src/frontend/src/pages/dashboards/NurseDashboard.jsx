
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CalendarDays,
  ClipboardList,
  Clock,
  FileText,
  RefreshCw,
  ShieldCheck,
  UserRound,
  Users,
  Eye,
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./NurseDashboard.css";

// ==================================================
// NURSE MENU
// ==================================================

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

// ==================================================
// HELPERS
// ==================================================

function getAccessToken() {
  return (
    sessionStorage.getItem("intellitriage_access_token") || ""
  );
}

function getPatientName(patient) {
  if (!patient) return "Patient details unavailable";

  const name = [
    patient.first_name || "",
    patient.last_name || "",
  ]
    .join(" ")
    .trim();

  return name || "Patient name unavailable";
}

function formatDate(value) {
  if (!value) return "Not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Not recorded";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getConditionText(value) {
  if (value === null || value === undefined || value === "") {
    return "No prediction output stored";
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return "No prediction output stored";
    }

    return value
      .map((item) => {
        if (typeof item === "string") return item;

        if (typeof item === "object" && item !== null) {
          return (
            item.condition ||
            item.name ||
            item.label ||
            item.disease ||
            JSON.stringify(item)
          );
        }

        return String(item);
      })
      .join(", ");
  }

  if (typeof value === "object") {
    return (
      value.condition ||
      value.name ||
      value.label ||
      value.disease ||
      JSON.stringify(value)
    );
  }

  return String(value);
}

// ==================================================
// METRIC CARD
// ==================================================

function MetricCard({ icon: Icon, title, value, detail }) {
  return (
    <article className="nurse-metric-card">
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

// ==================================================
// PATIENT MANAGEMENT CARD
// ==================================================

function ManagementCard({
  icon: Icon,
  title,
  description,
  buttonText,
  onClick,
}) {
  return (
    <article className="nurse-management-card">
      <span className="nurse-management-icon">
        <Icon size={22} />
      </span>

      <h3>{title}</h3>

      <p>{description}</p>

      <button type="button" onClick={onClick}>
        {buttonText}
        <ArrowRight size={16} />
      </button>
    </article>
  );
}

// ==================================================
// MAIN COMPONENT
// ==================================================

export default function NurseDashboard({
  staffName = "Nurse",
}) {
  const navigate = useNavigate();

  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // ------------------------------------------------
  // FETCH DASHBOARD DATA
  // ------------------------------------------------

  const loadDashboard = useCallback(async () => {
    const token = getAccessToken();

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await apiRequest(
        "/api/nurse/dashboard/overview",
        {
          method: "GET",
          accessToken: token,
        }
      );

      if (!response?.overview) {
        throw new Error(
          "Invalid nurse dashboard response."
        );
      }

      setDashboard({
        overview: response.overview,

        recentVisits: Array.isArray(response.recent_visits)
          ? response.recent_visits
          : [],

        emergencyCases: Array.isArray(response.emergency_cases)
          ? response.emergency_cases
          : [],

        assessmentResults: Array.isArray(
          response.assessment_results
        )
          ? response.assessment_results
          : [],

        assessmentsAvailable:
          response.assessments_available !== false,

        assessmentMessage:
          response.assessment_message || "",
      });

    } catch (err) {
      console.error("Nurse dashboard error:", err);

      if (
        err?.status === 401 ||
        err?.status === 403
      ) {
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
          "Unable to retrieve nurse dashboard information."
      );

    } finally {
      setLoading(false);
    }
  }, [navigate]);

  // ------------------------------------------------
  // INITIAL LOAD
  // ------------------------------------------------

  useEffect(() => {
    const loadTimer = window.setTimeout(() => {
      void loadDashboard();
    }, 0);

    return () => {
      window.clearTimeout(loadTimer);
    };
  }, [loadDashboard]);

  // ------------------------------------------------
  // RESPONSE DATA
  // ------------------------------------------------

  const overview = dashboard?.overview || {};
  const recentVisits = dashboard?.recentVisits || [];
  const emergencyCases = dashboard?.emergencyCases || [];
  const assessmentResults = dashboard?.assessmentResults || [];

  const assessmentsAvailable =
    dashboard?.assessmentsAvailable !== false;

  // ------------------------------------------------
  // OPEN CLINICAL REVIEW FOR A PARTICULAR VISIT
  // ------------------------------------------------

  const openClinicalReview = (visit, assessmentId = null) => {
    if (!visit?.id || !visit?.patient?.id) {
      setError(
        "Patient details are not available for this visit."
      );
      return;
    }

    navigate("/nurse/clinical-review", {
      state: {
        patient: visit.patient,
        visit_id: visit.id,
        visit,
        assessment_id: assessmentId || undefined,
      },
    });
  };

  // ------------------------------------------------
  // OPEN AN EMERGENCY CASE
  // ------------------------------------------------

  const openEmergencyCase = (item) => {
    const patient = item.patient;
    const visit = item.visit;

    if (!patient?.id || !item.visit_id) {
      setError(
        "The emergency assessment does not contain complete patient and visit details."
      );
      return;
    }

    navigate("/nurse/clinical-review", {
      state: {
        patient,
        visit_id: item.visit_id,
        visit,
        assessment_id: item.id,
      },
    });
  };

  // ------------------------------------------------
  // RENDER
  // ------------------------------------------------

  return (
    <DashboardLayout
      role="Nurse"
      staffName={staffName}
      menuItems={MENU_ITEMS}
    >
      <div className="nurse-home">

        {/* ==========================================
            WELCOME HEADER
        ========================================== */}

        <header className="nurse-hero">
          <div>
            <span className="nurse-eyebrow">
              NURSING / PATIENT CARE WORKSPACE
            </span>

            <h1>Welcome back, {staffName}</h1>

            <p>
              Manage patient records, visits and clinical
              assessment information.
            </p>
          </div>

          <div className="nurse-hero-actions">
            <button
              type="button"
              className="nurse-primary-button"
              onClick={() => navigate("/create-visit")}
            >
              <CalendarDays size={18} />
              Create New Visit
            </button>

            <button
              type="button"
              className="nurse-outline-button"
              onClick={() =>
                navigate("/registered-patients")
              }
            >
              <Users size={18} />
              View Patients
            </button>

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

              {loading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        </header>

        {/* ==========================================
            API ERROR
        ========================================== */}

        {error && (
          <div className="nurse-alert" role="alert">
            <AlertTriangle size={18} />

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

        {/* ==========================================
            OVERVIEW STATISTICS
        ========================================== */}

        <section className="nurse-metrics">
          <MetricCard
            icon={Users}
            title="Registered Patients"
            value={
              loading && !dashboard
                ? "—"
                : overview.total_patients ?? 0
            }
            detail="Total patient records"
          />

          <MetricCard
            icon={ClipboardList}
            title="Total Visits"
            value={
              loading && !dashboard
                ? "—"
                : overview.total_visits ?? 0
            }
            detail="Created patient visits"
          />

          <MetricCard
            icon={CalendarDays}
            title="Today's Visits"
            value={
              loading && !dashboard
                ? "—"
                : overview.today_visits ?? 0
            }
            detail="Visits recorded today"
          />

          <MetricCard
            icon={AlertTriangle}
            title="Emergency Cases"
            value={
              loading && !dashboard
                ? "—"
                : overview.emergency_cases ?? "—"
            }
            detail="Saved original Emergency results"
          />
        </section>

        {/* ==========================================
            PATIENT MANAGEMENT
            EXACTLY FOUR ITEMS
        ========================================== */}

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div>
              <span className="nurse-section-label">
                PATIENT MANAGEMENT
              </span>

              <h2>Patient Management</h2>

              <p>
                Manage registered patients and their clinical records.
              </p>
            </div>
          </div>

          <div className="nurse-management-grid">

            <ManagementCard
              icon={Users}
              title="Registered Patients"
              description="View, search and open registered patient records."
              buttonText="View Patients"
              onClick={() =>
                navigate("/registered-patients")
              }
            />

            <ManagementCard
              icon={FileText}
              title="Medical History"
              description="Record and review documented patient medical history."
              buttonText="Open Medical History"
              onClick={() =>
                navigate("/medical-history")
              }
            />

            <ManagementCard
              icon={CalendarDays}
              title="Create Visit"
              description="Create a new visit for an existing registered patient."
              buttonText="Create Visit"
              onClick={() =>
                navigate("/create-visit")
              }
            />

            <ManagementCard
              icon={ClipboardList}
              title="Assessment History"
              description="Review saved clinical assessment records for patients."
              buttonText="View Assessment History"
              onClick={() =>
                navigate("/assessment-history")
              }
            />

          </div>
        </section>

        {/* ==========================================
            EMERGENCY CASES
        ========================================== */}

        <section className="nurse-panel nurse-emergency-panel">
          <div className="nurse-section-heading">
            <div>
              <span className="nurse-section-label">
                EMERGENCY MONITORING
              </span>

              <h2>Emergency Cases</h2>

              <p>
                Only saved assessment records whose original
                urgency level is Emergency are displayed here.
              </p>
            </div>

            <span className="nurse-emergency-count">
              <AlertTriangle size={15} />
              {emergencyCases.length} cases
            </span>
          </div>

          {!assessmentsAvailable ? (
            <div className="nurse-empty-state">
              <AlertTriangle size={28} />

              <strong>Assessment records unavailable</strong>

              <span>
                {dashboard?.assessmentMessage ||
                  "Check the backend assessment table and server log."}
              </span>
            </div>
          ) : loading && !dashboard ? (
            <div className="nurse-empty-state">
              Loading emergency records...
            </div>
          ) : emergencyCases.length === 0 ? (
            <div className="nurse-no-emergency">
              <ShieldCheck size={35} />

              <strong>
                No saved Emergency assessment records found
              </strong>

              <span>
                Emergency cases appear here only after an
                Emergency result has been completed, validated
                and saved by the backend.
              </span>
            </div>
          ) : (
            <div className="nurse-emergency-list">
              {emergencyCases.map((item) => (
                <article
                  className="nurse-emergency-card"
                  key={item.id}
                >
                  <span className="nurse-emergency-icon">
                    <AlertTriangle size={23} />
                  </span>

                  <div className="nurse-emergency-details">
                    <span className="nurse-emergency-badge">
                      EMERGENCY
                    </span>

                    <h3>
                      {getPatientName(item.patient)}
                    </h3>

                    <p>
                      Patient ID: {item.patient_id}
                    </p>

                    <p>
                      Complaint:{" "}
                      {item.visit?.chief_complaint ||
                        "Not recorded"}
                    </p>

                    <small>
                      Visit ID: {item.visit_id}
                    </small>

                    <small>
                      Recorded: {formatDate(item.created_at)}
                    </small>
                  </div>

                  <button
                    type="button"
                    className="nurse-emergency-open"
                    onClick={() => openEmergencyCase(item)}
                  >
                    Open Clinical Review
                    <ArrowRight size={15} />
                  </button>
                </article>
              ))}
            </div>
          )}

          <p className="nurse-emergency-disclaimer">
            This section uses the original saved assessment urgency.
            It does not display doctor-approved or doctor-corrected
            results. A suspected emergency must receive immediate
            clinical attention without waiting for this dashboard.
          </p>
        </section>

        {/* ==========================================
            PATIENT ASSESSMENT / PREDICTION RESULTS
        ========================================== */}

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div>
              <span className="nurse-section-label">
                PATIENT-SPECIFIC RESULTS
              </span>

              <h2>Patient Assessment Results</h2>

              <p>
                Saved assessment output linked to the same patient,
                visit and assessment session.
              </p>
            </div>

            <button
              type="button"
              className="nurse-secondary-button"
              onClick={() =>
                navigate("/assessment-history")
              }
            >
              Assessment History
              <ArrowRight size={15} />
            </button>
          </div>

          {!assessmentsAvailable ? (
            <div className="nurse-empty-state">
              <AlertTriangle size={26} />

              <strong>Assessment results are unavailable</strong>

              <span>
                {dashboard?.assessmentMessage}
              </span>
            </div>
          ) : assessmentResults.length === 0 ? (
            <div className="nurse-empty-state">
              <ClipboardList size={30} />

              <strong>No saved assessment results yet</strong>

              <span>
                Completed and validated assessment records will
                appear here after they are saved for a patient visit.
              </span>
            </div>
          ) : (
            <div className="nurse-results-table-wrap">
              <table className="nurse-results-table">
                <thead>
                  <tr>
                    <th>Patient ID</th>
                    <th>Patient Name</th>
                    <th>Visit ID</th>
                    <th>Prediction / Possible Conditions</th>
                    <th>Original Urgency</th>
                    <th>Assessment Date</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {assessmentResults.map((item) => {
                    const prediction = getConditionText(
                      item.possible_conditions
                    );

                    const predictionAvailable =
                      item.prediction_status === "AVAILABLE";

                    return (
                      <tr key={item.id}>
                        <td className="nurse-table-id">
                          {item.patient_id}
                        </td>

                        <td>
                          <div className="nurse-table-patient">
                            <span>
                              <UserRound size={17} />
                            </span>

                            <div>
                              <strong>
                                {getPatientName(item.patient)}
                              </strong>

                              <small>
                                {item.patient?.patient_code ||
                                  "Patient code unavailable"}
                              </small>
                            </div>
                          </div>
                        </td>

                        <td className="nurse-table-id">
                          {item.visit_id}
                        </td>

                        <td>
                          <span
                            className={
                              predictionAvailable
                                ? "nurse-prediction-value"
                                : "nurse-prediction-pending"
                            }
                          >
                            {prediction}
                          </span>
                        </td>

                        <td>
                          {item.urgency_level || "Not assigned"}
                        </td>

                        <td>
                          {formatDate(item.created_at)}
                        </td>

                        <td>
                          <button
                            type="button"
                            className="nurse-view-result-button"
                            onClick={() =>
                              navigate("/assessment-history")
                            }
                            title="View assessment history"
                          >
                            <Eye size={16} />
                            View
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <div className="nurse-prediction-notice">
            <AlertTriangle size={17} />

            <p>
              The displayed possible conditions come only from
              stored backend assessment output. They are not an
              independently generated ML diagnosis. Disease
              prediction remains unavailable until the validated
              model and its feature contract are integrated.
            </p>
          </div>
        </section>

        {/* ==========================================
            RECENT PATIENT VISITS
            CLINICAL REVIEW IS ACCESSED HERE
        ========================================== */}

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div>
              <span className="nurse-section-label">
                CLINICAL WORKFLOW
              </span>

              <h2>Recent Patient Visits</h2>

              <p>
                Open Clinical Review for the specific patient visit.
              </p>
            </div>

            <button
              type="button"
              className="nurse-secondary-button"
              onClick={() => navigate("/create-visit")}
            >
              View All Visits
              <ArrowRight size={15} />
            </button>
          </div>

          {loading && !dashboard ? (
            <div className="nurse-empty-state">
              Loading patient visits...
            </div>
          ) : recentVisits.length === 0 ? (
            <div className="nurse-empty-state">
              <CalendarDays size={29} />

              <strong>No patient visits found</strong>

              <span>
                Create a visit to begin the clinical workflow.
              </span>

              <button
                type="button"
                className="nurse-primary-button"
                onClick={() => navigate("/create-visit")}
              >
                Create New Visit
              </button>
            </div>
          ) : (
            <div className="nurse-visits">
              {recentVisits.map((visit) => (
                <article
                  className="nurse-visit-row"
                  key={visit.id}
                >
                  <span className="nurse-visit-avatar">
                    <UserRound size={21} />
                  </span>

                  <div className="nurse-visit-copy">
                    <strong>
                      {getPatientName(visit.patient)}
                    </strong>

                    <small>
                      Patient ID: {visit.patient_id}
                    </small>

                    <p>
                      {visit.chief_complaint ||
                        "No chief complaint recorded"}
                    </p>

                    <time>
                      <Clock size={13} />
                      {formatDate(visit.created_at)}
                    </time>
                  </div>

                  <button
                    type="button"
                    className="nurse-open-review-button"
                    disabled={!visit.patient?.id}
                    onClick={() =>
                      openClinicalReview(visit)
                    }
                  >
                    Clinical Review
                    <ArrowRight size={15} />
                  </button>
                </article>
              ))}
            </div>
          )}
        </section>

        {/* SAFETY NOTICE */}

        <aside className="nurse-safety">
          <ShieldCheck size={20} />

          <p>
            <strong>Clinical safety:</strong>{" "}
            IntelliTriage supports clinical decisions and does
            not replace professional medical judgement. Emergency
            care must not be delayed while waiting for a prediction
            or dashboard update.
          </p>
        </aside>
      </div>
    </DashboardLayout>
  );
}
