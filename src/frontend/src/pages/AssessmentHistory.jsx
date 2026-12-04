
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  Search,
  ClipboardList,
  CalendarDays,
  UserRound,
  Eye,
  X,
  Clock,
  FileText,
  HeartPulse,
} from "lucide-react";

import "./AssessmentHistory.css";

const STORAGE_KEY = "intellitriage_assessments";

function AssessmentHistory() {
  const navigate = useNavigate();

  const [assessments, setAssessments] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedAssessment, setSelectedAssessment] = useState(null);

  useEffect(() => {
    const loadAssessments = () => {
      const savedData = localStorage.getItem(STORAGE_KEY);

      try {
        const parsedData = savedData ? JSON.parse(savedData) : [];
        setAssessments(Array.isArray(parsedData) ? parsedData : []);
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
              View and search previously recorded patient assessments.
            </p>
          </div>

          <button
            className="new-assessment-btn"
            onClick={() => navigate("/symptom-assessment")}
          >
            + New Assessment
          </button>
        </section>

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
              <p>Recorded assessment details</p>
            </div>

            <div className="history-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search assessments..."
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
              />
            </div>
          </div>

          <div className="history-table-wrapper">
            <table className="history-table">

              <thead>
                <tr>
                  <th>Assessment ID</th>
                  <th>Patient</th>
                  <th>Chief Complaint</th>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {filteredAssessments.length > 0 ? (
                  filteredAssessments.map((item) => (
                    <tr key={item.assessment_id}>

                      <td className="assessment-id-cell">
                        {item.assessment_id}
                      </td>

                      <td>
                        <div className="history-patient">
                          <div className="patient-avatar">
                            <UserRound size={17} />
                          </div>

                          <div>
                            <strong>{item.patient_name || "N/A"}</strong>
                            <span>{item.patient_id || "N/A"}</span>
                          </div>
                        </div>
                      </td>

                      <td>{item.chief_complaint || "N/A"}</td>

                      <td>
                        <span className="history-date">
                          <CalendarDays size={15} />
                          {item.assessment_date
                            ? new Date(item.assessment_date).toLocaleDateString()
                            : "N/A"}
                        </span>
                      </td>

                      <td>
                        <span className="history-status">
                          {item.status || "Pending Clinical Review"}
                        </span>
                      </td>

                      <td>
                        <button
                          className="view-assessment-btn"
                          onClick={() => setSelectedAssessment(item)}
                          aria-label={`View ${item.assessment_id}`}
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

                        <h3>No assessments found</h3>

                        <p>
                          {searchTerm
                            ? "Try another search term."
                            : "Saved assessments will appear here."}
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

      {/* ASSESSMENT DETAILS MODAL */}
      {selectedAssessment && (
        <div
          className="assessment-modal-overlay"
          onClick={() => setSelectedAssessment(null)}
        >
          <div
            className="assessment-details-modal"
            onClick={(event) => event.stopPropagation()}
          >

            <div className="assessment-modal-header">
              <div>
                <span>ASSESSMENT RECORD</span>
                <h2>Assessment Details</h2>
                <p>{selectedAssessment.assessment_id}</p>
              </div>

              <button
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
                  Patient Information
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Patient Name</span>
                    <strong>{selectedAssessment.patient_name || "N/A"}</strong>
                  </div>

                  <div>
                    <span>Patient ID</span>
                    <strong>{selectedAssessment.patient_id || "N/A"}</strong>
                  </div>

                  <div>
                    <span>Age</span>
                    <strong>{selectedAssessment.age || "N/A"}</strong>
                  </div>

                  <div>
                    <span>Gender</span>
                    <strong>{selectedAssessment.gender || "N/A"}</strong>
                  </div>
                </div>
              </div>

              {/* SYMPTOM INFORMATION */}
              <div className="assessment-detail-section">
                <h3>
                  <HeartPulse size={18} />
                  Symptom Information
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Chief Complaint</span>
                    <strong>{selectedAssessment.chief_complaint || "N/A"}</strong>
                  </div>

                  <div>
                    <span>Duration</span>
                    <strong>{selectedAssessment.duration || "N/A"}</strong>
                  </div>

                  <div>
                    <span>Pain Level</span>
                    <strong>{selectedAssessment.pain_level || "N/A"}</strong>
                  </div>
                </div>

                <div className="assessment-detail-full">
                  <span>Symptoms Description</span>
                  <p>{selectedAssessment.symptoms || "No description provided."}</p>
                </div>
              </div>

              {/* ADDITIONAL NOTES */}
              <div className="assessment-detail-section">
                <h3>
                  <FileText size={18} />
                  Additional Notes
                </h3>

                <div className="assessment-detail-full">
                  <p>{selectedAssessment.notes || "No additional notes."}</p>
                </div>
              </div>

              {/* ASSESSMENT STATUS */}
              <div className="assessment-detail-section">
                <h3>
                  <Clock size={18} />
                  Assessment Information
                </h3>

                <div className="assessment-detail-grid">
                  <div>
                    <span>Assessment Date</span>
                    <strong>
                      {formatDate(selectedAssessment.assessment_date)}
                    </strong>
                  </div>

                  <div>
                    <span>Review Status</span>
                    <strong>{selectedAssessment.status || "Pending Clinical Review"}</strong>
                  </div>
                </div>
              </div>

            </div>

            <div className="assessment-modal-footer">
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

export default AssessmentHistory;
