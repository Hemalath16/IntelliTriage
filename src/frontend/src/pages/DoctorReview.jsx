
import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ClipboardCheck,
  CheckCircle,
  AlertCircle,
  Clock,
  MessageSquare,
  RefreshCw,
  ShieldCheck
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./DoctorReview.css";

function DoctorReview() {
  const location = useLocation();
  const navigate = useNavigate();
  const { assessmentId: routeAssessmentId } = useParams();

  // Assessment can be passed from the previous page.
  const assessment = location.state?.assessment || {};

  const assessmentId =
    routeAssessmentId ||
    assessment.assessment_id ||
    assessment.id ||
    location.state?.assessmentId;

  // Reuse the token passed through navigation, or the existing
  // localStorage token if your login page stores it there.
  const accessToken =
    location.state?.accessToken ||
    localStorage.getItem("access_token") ||
    localStorage.getItem("accessToken");

  const [feedback, setFeedback] = useState("");
  const [correctedUrgency, setCorrectedUrgency] = useState("");
  const [correctionReason, setCorrectionReason] = useState("");

  const [feedbackHistory, setFeedbackHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const urgencyLevels = ["Emergency", "Urgent", "Routine"];

  const getErrorMessage = (err) => {
    if (err.status === 401) {
      return "Your session may have expired. Please log in again.";
    }

    if (err.status === 403) {
      return "Only authenticated doctors can submit clinical feedback.";
    }

    if (err.status === 404) {
      return "The requested assessment or feedback record was not found.";
    }

    return err.message || "Something went wrong. Please try again.";
  };

  // Load feedback history when the page opens.
  useEffect(() => {
    let active = true;

    async function loadFeedbackHistory() {
      if (!assessmentId) {
        setError("Assessment ID is missing. Please open this page from an assessment.");
        setLoadingHistory(false);
        return;
      }

      if (!accessToken) {
        setError("Authentication token is missing. Please log in again.");
        setLoadingHistory(false);
        return;
      }

      try {
        setLoadingHistory(true);

        const response = await apiRequest(
          `/api/triage/assessments/${encodeURIComponent(assessmentId)}/feedback-history`,
          { accessToken }
        );

        if (!active) return;

        const records =
          Array.isArray(response) ? response :
          response?.feedback_history ||
          response?.history ||
          response?.data ||
          [];

        setFeedbackHistory(Array.isArray(records) ? records : []);
      } catch (err) {
        if (active) {
          setError(getErrorMessage(err));
        }
      } finally {
        if (active) {
          setLoadingHistory(false);
        }
      }
    }

    loadFeedbackHistory();

    return () => {
      active = false;
    };
  }, [assessmentId, accessToken]);

  const handleFeedbackChange = (value) => {
    setFeedback(value);
    setError("");
    setSuccess("");

    if (value === "agree") {
      setCorrectedUrgency("");
      setCorrectionReason("");
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    setError("");
    setSuccess("");

    if (!assessmentId) {
      setError("Assessment ID is missing.");
      return;
    }

    if (!accessToken) {
      setError("Please log in again. Your authentication token is missing.");
      return;
    }

    if (!feedback) {
      setError("Please select agree or disagree.");
      return;
    }

    if (
      feedback === "disagree" &&
      !urgencyLevels.includes(correctedUrgency)
    ) {
      setError("Please select a valid corrected urgency.");
      return;
    }

    if (
      feedback === "disagree" &&
      !correctionReason.trim()
    ) {
      setError("Please provide a correction reason.");
      return;
    }

    const payload =
      feedback === "agree"
        ? {
            doctor_feedback: "agree"
          }
        : {
            doctor_feedback: "disagree",
            corrected_urgency: correctedUrgency,
            correction_reason: correctionReason.trim()
          };

    try {
      setSubmitting(true);

      await apiRequest(
        `/api/triage/assessments/${encodeURIComponent(assessmentId)}/feedback`,
        {
          method: "POST",
          body: payload,
          accessToken
        }
      );

      setSuccess("Doctor feedback submitted successfully.");

      // Refresh feedback history after successful submission.
      const historyResponse = await apiRequest(
        `/api/triage/assessments/${encodeURIComponent(assessmentId)}/feedback-history`,
        { accessToken }
      );

      const records =
        Array.isArray(historyResponse) ? historyResponse :
        historyResponse?.feedback_history ||
        historyResponse?.history ||
        historyResponse?.data ||
        [];

      setFeedbackHistory(Array.isArray(records) ? records : []);

      setFeedback("");
      setCorrectedUrgency("");
      setCorrectionReason("");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const formatValue = (value) => {
    if (value === null || value === undefined || value === "") {
      return "Not available";
    }

    if (Array.isArray(value)) {
      return value.length ? value.join(", ") : "None recorded";
    }

    if (typeof value === "object") {
      return JSON.stringify(value);
    }

    return String(value);
  };

  const formatDate = (value) => {
    if (!value) return "Not available";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
      ? String(value)
      : date.toLocaleString();
  };

  const getHistoryFeedback = (item) =>
    item.doctor_feedback ||
    item.feedback ||
    item.decision ||
    "Not available";

  const getHistoryUrgency = (item) =>
    item.corrected_urgency ||
    item.urgency ||
    "Not specified";

  const getHistoryReason = (item) =>
    item.correction_reason ||
    item.reason ||
    "No correction reason recorded";

  return (
    <div className="doctor-review-page">
      <header className="doctor-review-header">
        <button
          className="doctor-review-back"
          onClick={() => navigate(-1)}
          type="button"
        >
          <ArrowLeft size={18} />
          Back
        </button>

        <div>
          <h1>Doctor Review</h1>
          <p>Clinical review and AI triage feedback</p>
        </div>
      </header>

      <main className="doctor-review-content">

        {error && (
          <div className="doctor-review-alert error">
            <AlertCircle size={19} />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="doctor-review-alert success">
            <CheckCircle size={19} />
            <span>{success}</span>
          </div>
        )}

        <section className="doctor-review-card">
          <div className="doctor-review-card-heading">
            <ClipboardCheck size={21} />
            <h2>Assessment Information</h2>
          </div>

          <div className="doctor-review-details">
            <div>
              <span>Assessment ID</span>
              <strong>{formatValue(assessmentId)}</strong>
            </div>

            <div>
              <span>Patient Code</span>
              <strong>{formatValue(assessment.patient_code)}</strong>
            </div>

            <div>
              <span>Patient ID</span>
              <strong>{formatValue(assessment.patient_id)}</strong>
            </div>

            <div>
              <span>Visit ID</span>
              <strong>{formatValue(assessment.visit_id)}</strong>
            </div>

            <div>
              <span>Evaluation Status</span>
              <strong>
                {formatValue(assessment.evaluation_status)}
              </strong>
            </div>

            <div>
              <span>AI Urgency Level</span>
              <strong>
                {formatValue(
                  assessment.urgency_level ||
                  assessment.urgency ||
                  assessment.triage_level
                )}
              </strong>
            </div>
          </div>
        </section>

        <section className="doctor-review-card">
          <div className="doctor-review-card-heading">
            <ShieldCheck size={21} />
            <h2>AI Assessment Findings</h2>
          </div>

          <div className="doctor-review-findings">
            <div>
              <h3>Possible Conditions</h3>
              <p>
                {formatValue(assessment.possible_conditions)}
              </p>
            </div>

            <div>
              <h3>Red Flags</h3>
              <p>
                {formatValue(assessment.red_flags)}
              </p>
            </div>

            <div>
              <h3>AI Explanation</h3>
              <p>
                {formatValue(assessment.explanation)}
              </p>
            </div>

            <div>
              <h3>Missing Information</h3>
              <p>
                {formatValue(assessment.missing_information)}
              </p>
            </div>
          </div>
        </section>

        <section className="doctor-review-card">
          <div className="doctor-review-card-heading">
            <MessageSquare size={21} />
            <h2>Doctor Clinical Feedback</h2>
          </div>

          <p className="doctor-review-description">
            Review the AI assessment and record your clinical agreement
            or disagreement.
          </p>

          <form onSubmit={handleSubmit}>
            <div className="doctor-review-choice">
              <label
                className={`feedback-option ${
                  feedback === "agree" ? "selected" : ""
                }`}
              >
                <input
                  type="radio"
                  name="doctor_feedback"
                  value="agree"
                  checked={feedback === "agree"}
                  onChange={() => handleFeedbackChange("agree")}
                />

                <CheckCircle size={21} />

                <span>
                  <strong>Agree with AI assessment</strong>
                  <small>Confirm agreement with the AI result.</small>
                </span>
              </label>

              <label
                className={`feedback-option ${
                  feedback === "disagree" ? "selected" : ""
                }`}
              >
                <input
                  type="radio"
                  name="doctor_feedback"
                  value="disagree"
                  checked={feedback === "disagree"}
                  onChange={() => handleFeedbackChange("disagree")}
                />

                <AlertCircle size={21} />

                <span>
                  <strong>Disagree with AI assessment</strong>
                  <small>Provide a corrected urgency and reason.</small>
                </span>
              </label>
            </div>

            {feedback === "disagree" && (
              <div className="doctor-review-correction">
                <label htmlFor="correctedUrgency">
                  Corrected Urgency Level *
                </label>

                <select
                  id="correctedUrgency"
                  value={correctedUrgency}
                  onChange={(event) =>
                    setCorrectedUrgency(event.target.value)
                  }
                  required
                >
                  <option value="">Select corrected urgency</option>

                  {urgencyLevels.map((level) => (
                    <option key={level} value={level}>
                      {level}
                    </option>
                  ))}
                </select>

                <label htmlFor="correctionReason">
                  Clinical Correction Reason *
                </label>

                <textarea
                  id="correctionReason"
                  value={correctionReason}
                  onChange={(event) =>
                    setCorrectionReason(event.target.value)
                  }
                  placeholder="Explain the clinical reason for disagreeing..."
                  rows={5}
                  required
                />
              </div>
            )}

            <button
              type="submit"
              className="doctor-review-submit"
              disabled={submitting}
            >
              {submitting ? (
                <>
                  <RefreshCw size={17} className="review-spinner" />
                  Submitting...
                </>
              ) : (
                <>
                  <CheckCircle size={17} />
                  Submit Clinical Feedback
                </>
              )}
            </button>
          </form>
        </section>

        <section className="doctor-review-card">
          <div className="doctor-review-card-heading">
            <Clock size={21} />
            <h2>Previous Feedback History</h2>
          </div>

          {loadingHistory ? (
            <p className="doctor-review-empty">
              Loading feedback history...
            </p>
          ) : feedbackHistory.length === 0 ? (
            <p className="doctor-review-empty">
              No previous feedback records available.
            </p>
          ) : (
            <div className="feedback-history-list">
              {feedbackHistory.map((item, index) => (
                <article
                  className="feedback-history-item"
                  key={
                    item.id ||
                    item.feedback_id ||
                    `${index}-${getHistoryFeedback(item)}`
                  }
                >
                  <div className="history-item-top">
                    <strong>
                      {formatValue(getHistoryFeedback(item)).toUpperCase()}
                    </strong>

                    <span>
                      {formatDate(
                        item.created_at ||
                        item.submitted_at ||
                        item.feedback_date
                      )}
                    </span>
                  </div>

                  <p>
                    <b>Corrected urgency:</b>{" "}
                    {formatValue(getHistoryUrgency(item))}
                  </p>

                  <p>
                    <b>Correction reason:</b>{" "}
                    {formatValue(getHistoryReason(item))}
                  </p>

                  <p>
                    <b>Doctor:</b>{" "}
                    {formatValue(
                      item.doctor_name ||
                      item.created_by ||
                      item.doctor_id
                    )}
                  </p>
                </article>
              ))}
            </div>
          )}
        </section>

        <p className="doctor-review-disclaimer">
          IntelliTriage supports clinical decision-making. It does not
          replace professional medical judgment.
        </p>
      </main>
    </div>
  );
}

export default DoctorReview;
