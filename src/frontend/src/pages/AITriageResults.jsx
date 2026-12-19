
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../services/api";

import {
  Activity,
  ArrowLeft,
  ClipboardList,
  Search,
  Eye,
  BrainCircuit,
  ShieldCheck,
  X,
} from "lucide-react";

import "./AITriageResults.css";

// Safely format values returned by the backend.
function formatValue(value) {
  if (value === null || value === undefined || value === "") {
    return "Not available";
  }

  if (Array.isArray(value)) {
    return value.length
      ? value.map(formatValue).join(", ")
      : "None recorded";
  }

  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, item]) => `${key}: ${formatValue(item)}`)
      .join(" | ");
  }

  return String(value);
}

// Safely format assessment dates.
function formatDate(date) {
  if (!date) return "Not available";

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return "Not available";
  }

  return parsedDate.toLocaleString();
}

// Get the actual assessment ID.
function getAssessmentId(item) {
  return item.assessment_id || item.id || "";
}

// Get evaluation status without inventing a result.
function getEvaluationStatus(item) {
  return item.classification_status || "PENDING_CLINICAL_APPROVAL";
}

// Never display an urgency without verified approval metadata.
function getUrgencyLevel(item) {
  if (
    item.classification_status !== "APPROVED"
    || !item.protocol_version
    || !item.approval_reference
  ) return "Pending clinical approval";
  return item.urgency_level || "Not available";
}

function AITriageResults() {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token");

  const [assessments, setAssessments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAssessment, setSelectedAssessment] = useState(null);

  // Statistics based only on available records.
  const totalAssessments = assessments.length;

  const completedAssessments = assessments.filter(
    (item) => getUrgencyLevel(item) !== "Pending clinical approval"
  ).length;

  useEffect(() => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    let active = true;
    apiRequest("/api/nurse/assessment-history", { accessToken: token })
      .then((response) => {
        if (active) {
          setAssessments(
            Array.isArray(response?.assessment_history)
              ? response.assessment_history
              : []
          );
        }
      })
      .catch((error) => {
        if (!active) return;
        if (error?.status === 401 || error?.status === 403) {
          navigate("/login", { replace: true });
          return;
        }
        setLoadError(error?.message || "Unable to retrieve saved triage assessments.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token, navigate]);

  // Search assessment records.
  const filteredAssessments = useMemo(() => {
    const search = searchTerm.trim().toLowerCase();

    if (!search) return assessments;

    return assessments.filter((item) => {
      const searchableFields = [
        item.assessment_id,
        item.id,
        item.patient_id,
        item.patient_code,
        item.visit_id,
        item.evaluation_status,
        item.urgency_level,
        item.possible_conditions,
        item.red_flags,
        item.created_by,
        item.explanation,
        item.missing_information,
        item.created_at,
      ];

      return searchableFields.some((value) =>
        formatValue(value).toLowerCase().includes(search)
      );
    });
  }, [assessments, searchTerm]);

  // Close modal using Escape key.
  useEffect(() => {
    if (!selectedAssessment) return;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setSelectedAssessment(null);
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [selectedAssessment]);

  const closeModal = () => {
    setSelectedAssessment(null);
  };

  return (
    <div className="ai-results-page">

      {/* TOP NAVIGATION */}
      <header className="ai-results-topbar">

        <div className="ai-results-brand">

          <div className="ai-results-logo">
            <Activity size={23} />
          </div>

          <div>
            <h2>IntelliTriage</h2>
            <p>AI Clinical Decision Support</p>
          </div>

        </div>

        <button
          type="button"
          className="ai-results-back-btn"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={17} />
          Dashboard
        </button>

      </header>

      <main className="ai-results-container">

        {/* PAGE HEADING */}
        <section className="ai-results-heading">

          <div>

            <span className="ai-results-eyebrow">
              <BrainCircuit size={16} />
              CLINICAL DECISION SUPPORT
            </span>

            <h1>AI Triage Results</h1>

            <p>
              Review triage assessment information and clinical
              evaluation results.
            </p>

          </div>

        </section>

        {/* CLINICAL NOTICE */}
        <section className="ai-results-notice">

          <ShieldCheck size={22} />

          <div>

            <h3>Clinical Review Required</h3>

            <p>
              Triage results are intended to support clinical
              decision-making. Urgency levels and possible conditions
              must be reviewed by qualified healthcare professionals.
              IntelliTriage does not replace professional medical
              assessment.
            </p>

          </div>

        </section>

        {/* ASSESSMENT STATISTICS */}
        <section className="ai-results-stats">

          <div className="ai-results-stat-card">

            <div className="ai-stat-icon">
              <ClipboardList size={22} />
            </div>

            <div>
              <span>Total Assessments</span>
              <h2>{totalAssessments}</h2>
            </div>

          </div>

          <div className="ai-results-stat-card">

            <div className="ai-stat-icon pending">
              <ShieldCheck size={22} />
            </div>

            <div>
              <span>Approved Classifications</span>
              <h2>{completedAssessments}</h2>
            </div>

          </div>

        </section>

        {/* ASSESSMENT TABLE */}
        <section className="ai-results-table-card">

          <div className="ai-results-table-header">

            <div>
              <h2>Patient Assessment Records</h2>

              <p>
                Triage assessment records available for review
              </p>
            </div>

            <div className="ai-results-search">

              <Search size={18} />

              <input
                type="text"
                placeholder="Search assessment, patient or visit ID..."
                value={searchTerm}
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
                aria-label="Search triage assessment records"
              />

              {searchTerm && (
                <button
                  type="button"
                  className="ai-search-clear"
                  onClick={() => setSearchTerm("")}
                  aria-label="Clear search"
                  title="Clear search"
                >
                  <X size={16} />
                </button>
              )}

            </div>

          </div>

          <div className="ai-results-table-wrapper">

            <table className="ai-results-table">

              <thead>
                <tr>
                  <th>Assessment ID</th>
                  <th>Patient Code</th>
                  <th>Patient ID</th>
                  <th>Visit ID</th>
                  <th>Classification Status</th>
                  <th>Urgency Level</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>

        {loadError ? (
          <tr>
            <td colSpan="7"><div className="ai-results-empty" role="alert">{loadError}</div></td>
          </tr>
        ) : loading ? (
          <tr>
            <td colSpan="7"><div className="ai-results-empty" role="status">Loading saved triage assessments...</div></td>
          </tr>
        ) : filteredAssessments.length > 0 ? (

                  filteredAssessments.map((item, index) => (

                    <tr
                      key={
                        getAssessmentId(item) ||
                        `${item.patient_id || "patient"}-${item.visit_id || "visit"}-${index}`
                      }
                    >

                      <td className="ai-assessment-id">
                        {formatValue(getAssessmentId(item))}
                      </td>

                      <td>
                        {formatValue(item.patient_code)}
                      </td>

                      <td>
                        {formatValue(item.patient_id)}
                      </td>

                      <td>
                        {formatValue(item.visit_id)}
                      </td>

                      <td>
                        {formatValue(getEvaluationStatus(item))}
                      </td>

                      <td>
                        {formatValue(getUrgencyLevel(item))}
                      </td>

                      <td>

                        <button
                          type="button"
                          className="ai-view-btn"
                          onClick={() =>
                            setSelectedAssessment(item)
                          }
                          title="View triage details"
                          aria-label="View triage details"
                        >
                          <Eye size={17} />
                        </button>

                      </td>

                    </tr>

                  ))

                ) : (

                  <tr>
                    <td colSpan="7">

                      <div className="ai-results-empty">

                        <ClipboardList size={35} />

                        <h3>
                          {searchTerm
                            ? "No matching assessment records"
                            : "No assessment records available"}
                        </h3>

                        <p>
                          {searchTerm
                            ? "Try another search term or clear your search."
                            : "No saved final triage assessments are available. Draft reviews remain pending clinical approval and do not appear as final classifications."}
                        </p>

                        {searchTerm && (
                          <button
                            type="button"
                            className="ai-clear-search-btn"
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

      {/* TRIAGE ASSESSMENT DETAILS MODAL */}
      {selectedAssessment && (

        <div
          className="ai-modal-overlay"
          onClick={closeModal}
        >

          <div
            className="ai-details-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="ai-modal-title"
            onClick={(event) => event.stopPropagation()}
          >

            {/* MODAL HEADER */}
            <div className="ai-modal-header">

              <div>

                <span>TRIAGE ASSESSMENT RECORD</span>

                <h2 id="ai-modal-title">
                  Assessment Details
                </h2>

                <p>
                  Assessment ID:{" "}
                  {formatValue(getAssessmentId(selectedAssessment))}
                </p>

              </div>

              <button
                type="button"
                onClick={closeModal}
                aria-label="Close assessment details"
                title="Close"
              >
                <X size={21} />
              </button>

            </div>

            {/* MODAL BODY */}
            <div className="ai-modal-body">

              <div className="ai-detail-item">

                <span>Assessment ID</span>

                <strong>
                  {formatValue(getAssessmentId(selectedAssessment))}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Patient Code</span>

                <strong>
                  {formatValue(selectedAssessment.patient_code)}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Patient UUID</span>

                <strong>
                  {formatValue(selectedAssessment.patient_id)}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Visit ID</span>

                <strong>
                  {formatValue(selectedAssessment.visit_id)}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Evaluation Status</span>

                <strong>
                  {formatValue(
                    getEvaluationStatus(selectedAssessment)
                  )}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Urgency Level</span>

                <strong>
                  {formatValue(
                    getUrgencyLevel(selectedAssessment)
                  )}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Created By</span>

                <strong>
                  {formatValue(selectedAssessment.created_by)}
                </strong>

              </div>

              <div className="ai-detail-item">

                <span>Assessment Date</span>

                <strong>
                  {formatDate(selectedAssessment.created_at)}
                </strong>

              </div>

              <div className="ai-detail-item ai-detail-full">

                <span>Possible Conditions</span>

                <strong>
                  {formatValue(
                    selectedAssessment.possible_conditions
                  )}
                </strong>

              </div>

              <div className="ai-detail-item ai-detail-full">

                <span>Red Flags</span>

                <strong>
                  {formatValue(selectedAssessment.red_flags)}
                </strong>

              </div>

              <div className="ai-detail-item ai-detail-full">

                <span>Explanation</span>

                <strong>
                  {formatValue(selectedAssessment.explanation)}
                </strong>

              </div>

              <div className="ai-detail-item ai-detail-full">

                <span>Missing Information</span>

                <strong>
                  {formatValue(
                    selectedAssessment.missing_information
                  )}
                </strong>

              </div>

              {/* CLINICAL REVIEW NOTICE */}
              <div className="ai-pending-message">

                <ShieldCheck size={19} />

                <div>

                  <strong>Professional Clinical Review</strong>

                  <p>
                    Review the recorded triage information and make
                    clinical decisions according to approved clinical
                    protocols.
                  </p>

                </div>

              </div>

            </div>

            {/* MODAL FOOTER */}
            <div className="ai-modal-footer">

              <button
                type="button"
                onClick={closeModal}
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

export default AITriageResults;
