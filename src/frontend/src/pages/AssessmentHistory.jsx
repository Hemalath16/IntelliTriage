
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  Search,
  ClipboardList,
  UserRound,
  Eye,
  X,
  FileText,
  HeartPulse,
  AlertTriangle,
  BrainCircuit,
  Stethoscope,
} from "lucide-react";

import "./AssessmentHistory.css";

function AssessmentHistory() {
  const navigate = useNavigate();

  // Backend integration will populate these records later.
  const [assessments] = useState([]);

  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAssessment, setSelectedAssessment] = useState(null);

  const formatValue = (value) => {
    if (value === null || value === undefined || value === "") {
      return "Not available";
    }

    if (Array.isArray(value)) {
      return value.length > 0
        ? value.map(formatValue).join(", ")
        : "None recorded";
    }

    if (typeof value === "object") {
      return Object.entries(value)
        .map(([key, item]) => `${key}: ${formatValue(item)}`)
        .join(" | ");
    }

    return String(value);
  };

  const getAssessmentId = (item) => {
    return item.assessment_id || item.id || "Not available";
  };

  const getEvaluationStatus = (item) => {
    return item.evaluation_status || "Not available";
  };

  const getUrgencyLevel = (item) => {
    return (
      item.urgency_level ||
      item.urgency ||
      item.triage_level ||
      "Not available"
    );
  };

  const getAssessmentDate = (item) => {
    const date = item.created_at || item.created_on;

    if (!date) {
      return "Not available";
    }

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) {
      return formatValue(date);
    }

    return parsedDate.toLocaleString();
  };

  // Navigate to Doctor Review with the selected assessment.
  const openDoctorReview = () => {
    if (!selectedAssessment) return;

    const assessmentId = getAssessmentId(selectedAssessment);

    if (assessmentId === "Not available") {
      alert("Assessment ID is missing. Doctor Review cannot be opened.");
      return;
    }

    navigate(`/doctor-review/${encodeURIComponent(assessmentId)}`, {
      state: {
        assessment: selectedAssessment,
        accessToken:
          localStorage.getItem("access_token") ||
          localStorage.getItem("accessToken"),
      },
    });
  };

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

  // Search assessment information.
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
        item.urgency,
        item.possible_conditions,
        item.red_flags,
        item.explanation,
        item.missing_information,
        item.created_by,
        item.created_at,
      ];

      return searchableFields.some((field) =>
        formatValue(field).toLowerCase().includes(search)
      );
    });
  }, [assessments, searchTerm]);

  const closeModal = () => {
    setSelectedAssessment(null);
  };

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
              View and search previously recorded patient triage
              assessments.
            </p>
          </div>

          <button
            type="button"
            className="new-assessment-btn"
            onClick={() => navigate("/symptom-assessment")}
          >
            + New Assessment
          </button>
        </section>

        {/* CLINICAL INFORMATION NOTICE */}
        <div className="history-information-notice">
          <HeartPulse size={19} />

          <p>
            Clinical assessment information is displayed when
            available. This page does not independently calculate
            or assign clinical urgency levels.
          </p>
        </div>

        {/* STATISTICS */}
        <section className="history-stats">
          <div className="history-stat-card">
            <div className="stat-icon">
              <ClipboardList size={22} />
            </div>

            <div>
              <span>Total Assessments</span>
              <h2>{assessments.length}</h2>
            </div>
          </div>
        </section>

        {/* ASSESSMENT TABLE */}
        <section className="history-table-card">
          <div className="history-table-header">
            <div>
              <h2>All Assessments</h2>
              <p>Recorded patient triage assessment details</p>
            </div>

            <div className="history-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search assessment, patient or visit ID..."
                value={searchTerm}
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
                aria-label="Search assessments"
              />

              {searchTerm && (
                <button
                  type="button"
                  className="history-search-clear"
                  onClick={() => setSearchTerm("")}
                  aria-label="Clear search"
                  title="Clear search"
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
                  <th>Assessment ID</th>
                  <th>Patient ID</th>
                  <th>Visit ID</th>
                  <th>Evaluation Status</th>
                  <th>Urgency Level</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {filteredAssessments.length > 0 ? (
                  filteredAssessments.map((item, index) => (
                    <tr
                      key={
                        item.assessment_id ||
                        item.id ||
                        `${item.patient_id || "patient"}-${item.visit_id || index}`
                      }
                    >
                      <td className="assessment-id-cell">
                        {formatValue(getAssessmentId(item))}
                      </td>

                      <td>
                        {formatValue(item.patient_id)}
                      </td>

                      <td>
                        {formatValue(item.visit_id)}
                      </td>

                      <td>
                        <span className="history-status">
                          {formatValue(getEvaluationStatus(item))}
                        </span>
                      </td>

                      <td>
                        {formatValue(getUrgencyLevel(item))}
                      </td>

                      <td>
                        <button
                          type="button"
                          className="view-assessment-btn"
                          onClick={() => setSelectedAssessment(item)}
                          aria-label="View assessment details"
                          title="View assessment details"
                        >
                          <Eye size={17} />
                        </button>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="6">
                      <div className="history-empty">
                        <ClipboardList size={35} />

                        <h3>
                          {searchTerm
                            ? "No assessments found"
                            : "No assessment records available"}
                        </h3>

                        <p>
                          {searchTerm
                            ? "Try another search term or clear your search."
                            : "Assessment records will appear here when backend integration is completed."}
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
          onClick={closeModal}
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
                  Assessment ID:{" "}
                  {formatValue(getAssessmentId(selectedAssessment))}
                </p>
              </div>

              <button
                type="button"
                className="assessment-modal-close"
                onClick={closeModal}
                aria-label="Close details"
              >
                <X size={21} />
              </button>
            </div>

            <div className="assessment-modal-body">

              {/* PATIENT AND VISIT INFORMATION */}
              <div className="assessment-detail-section">
                <h3>
                  <UserRound size={18} />
                  Patient and Visit Information
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Assessment ID</span>
                    <strong>
                      {formatValue(getAssessmentId(selectedAssessment))}
                    </strong>
                  </div>

                  <div>
                    <span>Patient ID</span>
                    <strong>
                      {formatValue(selectedAssessment.patient_id)}
                    </strong>
                  </div>

                  <div>
                    <span>Patient Code</span>
                    <strong>
                      {formatValue(selectedAssessment.patient_code)}
                    </strong>
                  </div>

                  <div>
                    <span>Visit ID</span>
                    <strong>
                      {formatValue(selectedAssessment.visit_id)}
                    </strong>
                  </div>

                  <div>
                    <span>Created By</span>
                    <strong>
                      {formatValue(selectedAssessment.created_by)}
                    </strong>
                  </div>

                  <div>
                    <span>Assessment Date</span>
                    <strong>
                      {getAssessmentDate(selectedAssessment)}
                    </strong>
                  </div>
                </div>
              </div>

              {/* EVALUATION STATUS */}
              <div className="assessment-detail-section">
                <h3>
                  <ClipboardList size={18} />
                  Evaluation Status
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Evaluation Status</span>
                    <strong>
                      {formatValue(
                        getEvaluationStatus(selectedAssessment)
                      )}
                    </strong>
                  </div>
                </div>
              </div>

              {/* TRIAGE INFORMATION */}
              <div className="assessment-detail-section">
                <h3>
                  <BrainCircuit size={18} />
                  Triage Assessment Information
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Urgency Level</span>
                    <strong>
                      {formatValue(getUrgencyLevel(selectedAssessment))}
                    </strong>
                  </div>
                </div>

                <div className="assessment-detail-full">
                  <span>Possible Conditions</span>

                  <p>
                    {formatValue(
                      selectedAssessment.possible_conditions
                    )}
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
                    {formatValue(selectedAssessment.red_flags)}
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
                    {formatValue(selectedAssessment.explanation)}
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
                onClick={closeModal}
              >
                Close
              </button>

              <button
                type="button"
                className="doctor-review-action-btn"
                onClick={openDoctorReview}
                disabled={
                  !selectedAssessment.assessment_id &&
                  !selectedAssessment.id
                }
              >
                <Stethoscope size={17} />
                Doctor Review
              </button>

            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default AssessmentHistory;
