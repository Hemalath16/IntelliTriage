
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  ClipboardList,
  Search,
  UserRound,
  CalendarDays,
  Eye,
  BrainCircuit,
  Clock,
  ShieldCheck,
} from "lucide-react";

import "./AITriageResults.css";

const STORAGE_KEY = "intellitriage_assessments";

function AITriageResults() {
  const navigate = useNavigate();

  const [assessments, setAssessments] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAssessment, setSelectedAssessment] = useState(null);

  useEffect(() => {
    const loadAssessments = () => {
      try {
        const savedData = localStorage.getItem(STORAGE_KEY);
        const parsedData = savedData ? JSON.parse(savedData) : [];

        setAssessments(
          Array.isArray(parsedData) ? parsedData : []
        );
      } catch {
        setAssessments([]);
      }
    };

    loadAssessments();

    window.addEventListener("focus", loadAssessments);

    return () => {
      window.removeEventListener("focus", loadAssessments);
    };
  }, []);

  const filteredAssessments = assessments.filter((item) => {
    const search = searchTerm.toLowerCase();

    return (
      item.assessment_id?.toLowerCase().includes(search) ||
      item.patient_id?.toLowerCase().includes(search) ||
      item.patient_name?.toLowerCase().includes(search) ||
      item.chief_complaint?.toLowerCase().includes(search)
    );
  });

  const formatDate = (date) => {
    if (!date) return "N/A";

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) return "N/A";

    return parsedDate.toLocaleString();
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
              Review patient assessments and clinical evaluation status.
            </p>
          </div>
        </section>

        {/* CLINICAL NOTICE */}
        <section className="ai-results-notice">
          <ShieldCheck size={22} />

          <div>
            <h3>Clinical Review Required</h3>

            <p>
              Clinical severity classification and department
              recommendations will appear after integration of the
              clinically reviewed triage protocols. This page does
              not independently diagnose or classify patients.
            </p>
          </div>
        </section>

        {/* STATISTICS */}
        <section className="ai-results-stats">
          <div className="ai-results-stat-card">
            <div className="ai-stat-icon">
              <ClipboardList size={22} />
            </div>

            <div>
              <span>Total Assessments</span>
              <h2>{assessments.length}</h2>
            </div>
          </div>

          <div className="ai-results-stat-card">
            <div className="ai-stat-icon pending">
              <Clock size={22} />
            </div>

            <div>
              <span>Awaiting Clinical Review</span>
              <h2>
                {assessments.filter(
                  (item) =>
                    !item.status ||
                    item.status === "Pending Clinical Review"
                ).length}
              </h2>
            </div>
          </div>
        </section>

        {/* ASSESSMENT RECORDS */}
        <section className="ai-results-table-card">

          <div className="ai-results-table-header">
            <div>
              <h2>Patient Assessment Records</h2>
              <p>Assessment records available for clinical review</p>
            </div>

            <div className="ai-results-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search patient or assessment..."
                value={searchTerm}
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
              />
            </div>
          </div>

          <div className="ai-results-table-wrapper">
            <table className="ai-results-table">

              <thead>
                <tr>
                  <th>Assessment ID</th>
                  <th>Patient</th>
                  <th>Chief Complaint</th>
                  <th>Assessment Date</th>
                  <th>Review Status</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {filteredAssessments.length > 0 ? (
                  filteredAssessments.map((item) => (
                    <tr key={item.assessment_id}>

                      <td className="ai-assessment-id">
                        {item.assessment_id || "N/A"}
                      </td>

                      <td>
                        <div className="ai-patient-info">
                          <div className="ai-patient-avatar">
                            <UserRound size={17} />
                          </div>

                          <div>
                            <strong>
                              {item.patient_name || "N/A"}
                            </strong>

                            <span>
                              {item.patient_id || "N/A"}
                            </span>
                          </div>
                        </div>
                      </td>

                      <td>
                        {item.chief_complaint || "N/A"}
                      </td>

                      <td>
                        <span className="ai-assessment-date">
                          <CalendarDays size={15} />

                          {item.assessment_date
                            ? new Date(
                                item.assessment_date
                              ).toLocaleDateString()
                            : "N/A"}
                        </span>
                      </td>

                      <td>
                        <span className="ai-review-status">
                          {item.status || "Pending Clinical Review"}
                        </span>
                      </td>

                      <td>
                        <button
                          className="ai-view-btn"
                          onClick={() =>
                            setSelectedAssessment(item)
                          }
                          title="View assessment"
                          aria-label="View assessment"
                        >
                          <Eye size={17} />
                        </button>
                      </td>

                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="6">
                      <div className="ai-results-empty">
                        <ClipboardList size={35} />

                        <h3>No assessment records found</h3>

                        <p>
                          Saved patient assessments will appear here.
                        </p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>

            </table>
          </div>
        </section>

      </main>

      {/* ASSESSMENT DETAILS */}
      {selectedAssessment && (
        <div
          className="ai-modal-overlay"
          onClick={() => setSelectedAssessment(null)}
        >
          <div
            className="ai-details-modal"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="ai-modal-header">
              <div>
                <span>ASSESSMENT RECORD</span>
                <h2>Patient Assessment</h2>
                <p>{selectedAssessment.assessment_id}</p>
              </div>

              <button
                onClick={() => setSelectedAssessment(null)}
                aria-label="Close"
              >
                ×
              </button>
            </div>

            <div className="ai-modal-body">
              <div className="ai-detail-item">
                <span>Patient Name</span>
                <strong>
                  {selectedAssessment.patient_name || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Patient ID</span>
                <strong>
                  {selectedAssessment.patient_id || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Age / Gender</span>
                <strong>
                  {selectedAssessment.age || "N/A"} /{" "}
                  {selectedAssessment.gender || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Chief Complaint</span>
                <strong>
                  {selectedAssessment.chief_complaint || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Symptoms</span>
                <strong>
                  {selectedAssessment.symptoms || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Duration</span>
                <strong>
                  {selectedAssessment.duration || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Pain Level</span>
                <strong>
                  {selectedAssessment.pain_level || "N/A"}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Assessment Date</span>
                <strong>
                  {formatDate(selectedAssessment.assessment_date)}
                </strong>
              </div>

              <div className="ai-detail-item">
                <span>Additional Notes</span>
                <strong>
                  {selectedAssessment.notes || "No additional notes"}
                </strong>
              </div>

              <div className="ai-pending-message">
                <Clock size={19} />

                <div>
                  <strong>Clinical classification pending</strong>

                  <p>
                    No AI severity level or department recommendation
                    has been generated yet.
                  </p>
                </div>
              </div>
            </div>

            <div className="ai-modal-footer">
              <button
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

export default AITriageResults;
