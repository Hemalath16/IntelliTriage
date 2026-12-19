
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  AlertCircle,
  Search,
  ClipboardList,
  UserRound,
  Eye,
  X,
  FileText,
  HeartPulse,
  AlertTriangle,
  BrainCircuit,
  RefreshCw,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./AssessmentHistory.css";

// ==================================================
// HELPERS
// ==================================================

function formatValue(value) {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return "Not available";
  }

  if (Array.isArray(value)) {
    if (!value.length) return "None recorded";

    return value
      .map((item) => formatValue(item))
      .join(", ");
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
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

function getAssessmentDate(item) {
  const value = item.created_at || item.created_on;

  if (!value) return "Not available";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Not available";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getConditions(item) {
  return formatValue(item.possible_conditions);
}

// ==================================================
// MAIN COMPONENT
// ==================================================

export default function AssessmentHistory() {
  const navigate = useNavigate();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [assessments, setAssessments] = useState([]);

  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAssessment, setSelectedAssessment] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // ------------------------------------------------
  // LOAD SAVED ASSESSMENT HISTORY
  // ------------------------------------------------

  const loadHistory = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await apiRequest(
        "/api/nurse/assessment-history",
        {
          method: "GET",
          accessToken: token,
        }
      );

      setAssessments(
        Array.isArray(response?.assessment_history)
          ? response.assessment_history
          : []
      );

    } catch (err) {
      console.error("Assessment history error:", err);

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
          "Unable to retrieve assessment history."
      );

      setAssessments([]);

    } finally {
      setLoading(false);
    }
  }, [token, navigate]);

  // ------------------------------------------------
  // INITIAL LOAD
  // ------------------------------------------------

  useEffect(() => {
    const initialLoadTimeout = window.setTimeout(() => {
      void loadHistory();
    }, 0);

    return () => {
      window.clearTimeout(initialLoadTimeout);
    };
  }, [loadHistory]);

  // ------------------------------------------------
  // SEARCH
  // ------------------------------------------------

  const filteredAssessments = useMemo(() => {
    const search = searchTerm.trim().toLowerCase();

    if (!search) return assessments;

    return assessments.filter((item) => {
      const values = [
        item.id,
        item.patient_id,
        item.patient?.patient_code,
        getPatientName(item.patient),
        item.visit_id,
        item.urgency_level,
        item.possible_conditions,
        item.red_flags,
        item.created_at,
      ];

      return values.some((value) =>
        formatValue(value).toLowerCase().includes(search)
      );
    });
  }, [assessments, searchTerm]);

  // ------------------------------------------------
  // CLOSE DETAILS MODAL
  // ------------------------------------------------

  useEffect(() => {
    if (!selectedAssessment) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setSelectedAssessment(null);
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener(
        "keydown",
        handleKeyDown
      );
    };
  }, [selectedAssessment]);

  // ------------------------------------------------
  // RENDER
  // ------------------------------------------------

  return (
    <div className="assessment-history-page">

      {/* TOP NAVIGATION */}

      <header className="history-topbar">
        <div className="history-brand">
          <div className="history-logo">
            <Activity size={23} />
          </div>

          <div>
            <h2>IntelliTriage</h2>
            <p>Clinical Assessment Records</p>
          </div>
        </div>

        <button
          type="button"
          className="history-back-btn"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={17} />
          Dashboard
        </button>
      </header>

      <main className="history-container">

        {/* PAGE HEADING */}

        <section className="history-heading">
          <div>
            <span className="history-eyebrow">
              <ClipboardList size={15} />
              ASSESSMENT MANAGEMENT
            </span>

            <h1>Assessment History</h1>

            <p>
              View and search saved patient-specific
              clinical assessment records.
            </p>
          </div>

          <button
            type="button"
            className="new-assessment-btn"
            onClick={() => navigate("/create-visit")}
          >
            Create Patient Visit
          </button>
        </section>

        {/* INFORMATION NOTICE */}

        <div className="history-information-notice">
          <HeartPulse size={19} />

          <p>
            Assessment results are retrieved from saved patient
            records. This page does not display doctor feedback
            or doctor-corrected urgency.
          </p>
        </div>

        {/* ERROR */}

        {error && (
          <div
            className="history-information-notice"
            role="alert"
          >
            <AlertCircle size={19} />

            <p>{error}</p>

            <button
              type="button"
              onClick={loadHistory}
              disabled={loading}
            >
              Retry
            </button>
          </div>
        )}

        {/* STATISTICS */}

        <section className="history-stats">
          <div className="history-stat-card">
            <div className="stat-icon">
              <ClipboardList size={22} />
            </div>

            <div>
              <span>Saved Assessments</span>
              <h2>
                {loading ? "—" : assessments.length}
              </h2>
            </div>
          </div>

          <div className="history-stat-card">
            <div className="stat-icon">
              <UserRound size={22} />
            </div>

            <div>
              <span>Patients Assessed</span>
              <h2>
                {loading
                  ? "—"
                  : new Set(
                      assessments
                        .map((item) => item.patient_id)
                        .filter(Boolean)
                    ).size}
              </h2>
            </div>
          </div>
        </section>

        {/* ASSESSMENT TABLE */}

        <section className="history-table-card">
          <div className="history-table-header">
            <div>
              <h2>Patient Assessment Records</h2>

              <p>
                Original saved assessment information.
              </p>
            </div>

            <div className="history-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search patient, assessment or visit ID..."
                value={searchTerm}
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
                aria-label="Search assessment history"
              />

              {searchTerm && (
                <button
                  type="button"
                  className="history-search-clear"
                  onClick={() => setSearchTerm("")}
                  aria-label="Clear search"
                >
                  <X size={16} />
                </button>
              )}
            </div>
          </div>

          <div className="history-table-wrapper">
            <table className="history-table">
              <thead>
                <tr>
                  <th>Patient</th>
                  <th>Patient ID</th>
                  <th>Visit ID</th>
                  <th>Possible Conditions</th>
                  <th>Classification Status</th>
                  <th>Assessment Date</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan="7">
                      <div className="history-empty">
                        <RefreshCw size={30} />
                        <h3>Loading assessment history...</h3>
                      </div>
                    </td>
                  </tr>
                ) : filteredAssessments.length > 0 ? (
                  filteredAssessments.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="history-patient">
                          <span className="patient-avatar">
                            <UserRound size={19} />
                          </span>

                          <div>
                            <strong>
                              {getPatientName(item.patient)}
                            </strong>

                            <span>
                              {item.patient?.patient_code ||
                                "Patient code unavailable"}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td className="assessment-id-cell">
                        {formatValue(item.patient_id)}
                      </td>

                      <td>
                        {formatValue(item.visit_id)}
                      </td>

                      <td>
                        {getConditions(item)}
                      </td>

                      <td>
                        <span className="history-status">
                          {formatValue(item.classification_status || "PENDING_CLINICAL_APPROVAL")}
                        </span>
                      </td>

                      <td>
                        <span className="history-date">
                          {getAssessmentDate(item)}
                        </span>
                      </td>

                      <td>
                        <button
                          type="button"
                          className="view-assessment-btn"
                          onClick={() =>
                            setSelectedAssessment(item)
                          }
                          title="View assessment details"
                          aria-label="View assessment details"
                        >
                          <Eye size={17} />
                        </button>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="7">
                      <div className="history-empty">
                        <ClipboardList size={35} />

                        <h3>
                          {searchTerm
                            ? "No matching assessment records"
                            : "No saved assessment records"}
                        </h3>

                        <p>
                          {searchTerm
                            ? "Try a different search term."
                            : "Completed and saved assessment records will appear here."}
                        </p>

                        {searchTerm && (
                          <button
                            type="button"
                            className="history-clear-search-btn"
                            onClick={() => setSearchTerm("")}
                          >
                            Clear Search
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      {/* ASSESSMENT DETAILS MODAL */}

      {selectedAssessment && (
        <div
          className="assessment-modal-overlay"
          onClick={() => setSelectedAssessment(null)}
        >
          <div
            className="assessment-details-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="assessment-modal-title"
            onClick={(event) => event.stopPropagation()}
          >
            {/* MODAL HEADER */}

            <div className="assessment-modal-header">
              <div>
                <span>ASSESSMENT RECORD</span>

                <h2 id="assessment-modal-title">
                  Assessment Details
                </h2>

                <p>
                  Assessment ID: {selectedAssessment.id}
                </p>
              </div>

              <button
                type="button"
                className="assessment-modal-close"
                onClick={() => setSelectedAssessment(null)}
                aria-label="Close details"
              >
                <X size={21} />
              </button>
            </div>

            <div className="assessment-modal-body">

              {/* PATIENT INFORMATION */}

              <div className="assessment-detail-section">
                <h3>
                  <UserRound size={18} />
                  Patient and Visit Information
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Patient Name</span>

                    <strong>
                      {getPatientName(selectedAssessment.patient)}
                    </strong>
                  </div>

                  <div>
                    <span>Patient Code</span>

                    <strong>
                      {formatValue(
                        selectedAssessment.patient?.patient_code
                      )}
                    </strong>
                  </div>

                  <div>
                    <span>Patient ID</span>

                    <strong>
                      {formatValue(selectedAssessment.patient_id)}
                    </strong>
                  </div>

                  <div>
                    <span>Visit ID</span>

                    <strong>
                      {formatValue(selectedAssessment.visit_id)}
                    </strong>
                  </div>

                  <div>
                    <span>Assessment Date</span>

                    <strong>
                      {getAssessmentDate(selectedAssessment)}
                    </strong>
                  </div>

                  <div>
                    <span>Created By</span>

                    <strong>
                      {formatValue(selectedAssessment.created_by)}
                    </strong>
                  </div>
                </div>
              </div>

              {/* ASSESSMENT OUTPUT */}

              <div className="assessment-detail-section">
                <h3>
                  <BrainCircuit size={18} />
                  Assessment Output
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Classification Status</span>

                    <strong>
                      {formatValue(
                        selectedAssessment.classification_status || "PENDING_CLINICAL_APPROVAL"
                      )}
                    </strong>
                  </div>
                </div>

                <div className="assessment-detail-full">
                  <span>Possible Conditions / Stored Output</span>

                  <p>
                    {getConditions(selectedAssessment)}
                  </p>
                </div>
              </div>

              {/* RED FLAGS */}

              <div className="assessment-detail-section">
                <h3>
                  <AlertTriangle size={18} />
                  Red Flags
                </h3>

                <div className="assessment-detail-full">
                  <p>
                    {formatValue(
                      selectedAssessment.red_flags
                    )}
                  </p>
                </div>
              </div>

              {/* EXPLANATION */}

              <div className="assessment-detail-section">
                <h3>
                  <FileText size={18} />
                  Assessment Explanation
                </h3>

                <div className="assessment-detail-full">
                  <p>
                    {formatValue(
                      selectedAssessment.explanation
                    )}
                  </p>
                </div>
              </div>

              {/* MISSING INFORMATION */}

              <div className="assessment-detail-section">
                <h3>
                  <HeartPulse size={18} />
                  Missing Information
                </h3>

                <div className="assessment-detail-full">
                  <p>
                    {formatValue(
                      selectedAssessment.missing_information
                    )}
                  </p>
                </div>
              </div>
            </div>

            {/* MODAL FOOTER */}

            <div className="assessment-modal-footer">
              <button
                type="button"
                onClick={() => setSelectedAssessment(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
