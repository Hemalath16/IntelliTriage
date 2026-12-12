
import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import {
  ArrowLeft,
  ClipboardCheck,
  CheckCircle,
  AlertCircle,
  Clock,
  MessageSquare,
  RefreshCw,
  ShieldCheck,
  UserRound,
  Activity
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./DoctorReview.css";
import DoctorDiseasePredictionFeedback from "../components/DoctorDiseasePredictionFeedback";

const URGENCY_LEVELS = [
  "Emergency",
  "Urgent",
  "Routine"
];


function formatValue(value) {
  if (value === null || value === undefined || value === "") {
    return "Not available";
  }

  if (Array.isArray(value)) {
    return value.length
      ? value.map(item => (
          typeof item === "object"
            ? JSON.stringify(item)
            : String(item)
        )).join(", ")
      : "None recorded";
  }

  if (typeof value === "object") {
    return JSON.stringify(value, null, 2);
  }

  return String(value);
}


function formatDate(value) {
  if (!value) return "Not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return String(value);
  }

  return date.toLocaleString("en-IN");
}


export default function DoctorReview() {
  const navigate = useNavigate();
  const { assignmentId } = useParams();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [record, setRecord] = useState(null);

  const [feedback, setFeedback] = useState("");
  const [correctedUrgency, setCorrectedUrgency] = useState("");
  const [correctionReason, setCorrectionReason] = useState("");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");


  const loadRecord = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    if (!assignmentId) {
      setError("Assignment ID is missing.");
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError("");

      const response = await apiRequest(
        `/api/doctor/assignments/${encodeURIComponent(assignmentId)}/clinical-record`,
        { accessToken: token }
      );

      setRecord(response);

    } catch (err) {
      setError(
        err.message || "Unable to retrieve assigned clinical records."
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
  }, [token, assignmentId, navigate]);


  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void loadRecord();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [loadRecord]);


  const submitFeedback = async (event) => {
    event.preventDefault();

    setError("");
    setSuccess("");

    const assessmentId = record?.assessment_id;
    const assignment = record?.assignment;

    if (!assessmentId) {
      setError(
        "There is no assessment ID associated with this assignment."
      );
      return;
    }

    if (assignment?.assignment_status !== "ACCEPTED") {
      setError(
        "Accept the assignment before submitting clinical feedback."
      );
      return;
    }

    if (!feedback) {
      setError("Select agree or disagree.");
      return;
    }

    if (
      feedback === "disagree" &&
      !URGENCY_LEVELS.includes(correctedUrgency)
    ) {
      setError("Select a valid corrected urgency.");
      return;
    }

    if (
      feedback === "disagree" &&
      !correctionReason.trim()
    ) {
      setError("Enter the clinical correction reason.");
      return;
    }

    try {
      setSubmitting(true);

      await apiRequest(
        `/api/triage/assessments/${encodeURIComponent(assessmentId)}/feedback`,
        {
          method: "POST",
          accessToken: token,
          body: {
            doctor_feedback: feedback,
            corrected_urgency:
              feedback === "disagree"
                ? correctedUrgency
                : null,
            correction_reason:
              feedback === "disagree"
                ? correctionReason.trim()
                : null
          }
        }
      );

      setSuccess("Clinical feedback submitted successfully.");

      setFeedback("");
      setCorrectedUrgency("");
      setCorrectionReason("");

      await loadRecord();

    } catch (err) {
      setError(
        err.message || "Unable to submit clinical feedback."
      );
    } finally {
      setSubmitting(false);
    }
  };


  if (loading) {
    return (
      <div className="doctor-review-page">
        <p>Loading assigned clinical record...</p>
      </div>
    );
  }


  const patient = record?.patient || {};
  const visit = record?.visit || {};
  const assignment = record?.assignment || {};
  const triage = record?.triage_assessment || null;

  const symptoms = record?.symptoms || [];
  const vitals = record?.vital_signs || null;
  const observations = record?.clinical_observations || [];
  const history = record?.feedback_history || [];

  const patientName = (
    `${patient.first_name || ""} ${patient.last_name || ""}`.trim()
    || "Patient name unavailable"
  );


  return (
    <div className="doctor-review-page">

      <header className="doctor-review-header">

        <button
          className="doctor-review-back"
          type="button"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={18} />
          Dashboard
        </button>

        <div>
          <h1>Doctor Clinical Review</h1>
          <p>Assigned patient and assessment review</p>
        </div>

        <button
          type="button"
          onClick={loadRecord}
          disabled={loading}
        >
          <RefreshCw size={17} />
          Refresh
        </button>

      </header>


      <main className="doctor-review-content">

        {error && (
          <div className="doctor-review-alert error" role="alert">
            <AlertCircle size={19} />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="doctor-review-alert success" role="status">
            <CheckCircle size={19} />
            <span>{success}</span>
          </div>
        )}


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <UserRound size={21} />
            <h2>Patient Information</h2>
          </div>

          <div className="doctor-review-details">

            <div>
              <span>Patient name</span>
              <strong>{patientName}</strong>
            </div>

            <div>
              <span>Patient code</span>
              <strong>{formatValue(patient.patient_code)}</strong>
            </div>

            <div>
              <span>Patient ID</span>
              <strong>{formatValue(patient.id)}</strong>
            </div>

            <div>
              <span>Date of birth</span>
              <strong>{formatValue(patient.date_of_birth)}</strong>
            </div>

            <div>
              <span>Gender</span>
              <strong>{formatValue(patient.gender)}</strong>
            </div>

            <div>
              <span>Visit ID</span>
              <strong>{formatValue(visit.id)}</strong>
            </div>

          </div>

        </section>


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <ClipboardCheck size={21} />
            <h2>Assignment Information</h2>
          </div>

          <div className="doctor-review-details">

            <div>
              <span>Assignment ID</span>
              <strong>{formatValue(assignment.id)}</strong>
            </div>

            <div>
              <span>Assignment status</span>
              <strong>{formatValue(assignment.assignment_status)}</strong>
            </div>

            <div>
              <span>Department</span>
              <strong>{formatValue(assignment.department)}</strong>
            </div>

            <div>
              <span>Speciality</span>
              <strong>{formatValue(assignment.speciality)}</strong>
            </div>

            <div>
              <span>Assessment ID</span>
              <strong>{formatValue(record?.assessment_id)}</strong>
            </div>

            <div>
              <span>Assignment date</span>
              <strong>{formatDate(assignment.created_at)}</strong>
            </div>

          </div>

        </section>


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <Activity size={21} />
            <h2>Symptoms Recorded by Nurse</h2>
          </div>

          {symptoms.length === 0 ? (
            <p className="doctor-review-empty">
              No symptoms were recorded for this visit.
            </p>
          ) : (
            <div className="doctor-review-findings">

              {symptoms.map((item, index) => (
                <article key={`${item.symptom_name}-${index}`}>
                  <h3>{item.symptom_name || "Symptom"}</h3>

                  <p>
                    Description: {formatValue(item.description)}
                  </p>

                  <p>
                    Duration: {formatValue(item.duration)}
                  </p>

                  <p>
                    Severity: {formatValue(item.severity)}
                  </p>
                </article>
              ))}

            </div>
          )}

        </section>


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <Activity size={21} />
            <h2>Vital Signs</h2>
          </div>

          {vitals ? (
            <pre className="doctor-review-data">
              {JSON.stringify(vitals, null, 2)}
            </pre>
          ) : (
            <p className="doctor-review-empty">
              No vital-sign record was found for this visit.
            </p>
          )}

        </section>


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <ClipboardCheck size={21} />
            <h2>Structured Clinical Observations</h2>
          </div>

          {observations.length === 0 ? (
            <p className="doctor-review-empty">
              No structured observations were recorded for this assessment session.
            </p>
          ) : (
            <div className="doctor-review-findings">

              {observations.map((item, index) => (
                <article key={item.observation_id || index}>

                  <h3>
                    {item.observation_name || item.observation_code}
                  </h3>

                  <p>
                    Status: {formatValue(item.status)}
                  </p>

                  <p>
                    Value: {formatValue(
                      item.numeric_value ??
                      item.text_value ??
                      item.boolean_value
                    )}
                  </p>

                  <p>
                    Notes: {formatValue(item.notes)}
                  </p>

                  <p>
                    Recorded: {formatDate(item.recorded_at)}
                  </p>

                </article>
              ))}

            </div>
          )}

        </section>


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <ShieldCheck size={21} />
            <h2>AI Assessment Findings</h2>
          </div>

          {!triage ? (
            <div className="doctor-review-empty">
              <strong>No saved AI assessment is available.</strong>
              <p>
                The current evaluator may return draft/shadow findings
                without creating a saved triage assessment.
                Review the clinical observations and patient records.
                Do not treat missing AI output as a clinical finding.
              </p>
            </div>
          ) : (
            <div className="doctor-review-findings">

              <article>
                <h3>Urgency level stored in assessment</h3>
                <p>{formatValue(triage.urgency_level)}</p>
              </article>

              <article>
                <h3>Possible conditions</h3>
                <pre className="doctor-review-data">
                  {formatValue(triage.possible_conditions)}
                </pre>
              </article>

              <article>
                <h3>Red flags</h3>
                <pre className="doctor-review-data">
                  {formatValue(triage.red_flags)}
                </pre>
              </article>

              <article>
                <h3>Explanation</h3>
                <pre className="doctor-review-data">
                  {formatValue(triage.explanation)}
                </pre>
              </article>

              <article>
                <h3>Missing information</h3>
                <pre className="doctor-review-data">
                  {formatValue(triage.missing_information)}
                </pre>
              </article>

            </div>
          )}

        </section>
        <DoctorDiseasePredictionFeedback
  assignmentId={assignmentId}
/>


        {triage && (
          <section className="doctor-review-card">

            <div className="doctor-review-card-heading">
              <MessageSquare size={21} />
              <h2>Doctor Clinical Feedback</h2>
            </div>

            <p className="doctor-review-description">
              Record your agreement or disagreement with the stored
              triage assessment. Your feedback is saved through the
              existing doctor-feedback backend function.
            </p>

            {assignment.assignment_status !== "ACCEPTED" && (
              <p className="doctor-review-empty">
                Accept this assignment before submitting feedback.
              </p>
            )}

            <form onSubmit={submitFeedback}>

              <div className="doctor-review-choice">

                <label className={`feedback-option ${feedback === "agree" ? "selected" : ""}`}>
                  <input
                    type="radio"
                    name="doctor_feedback"
                    value="agree"
                    checked={feedback === "agree"}
                    onChange={() => setFeedback("agree")}
                    disabled={assignment.assignment_status !== "ACCEPTED"}
                  />

                  <CheckCircle size={21} />

                  <span>
                    <strong>Agree with assessment</strong>
                    <small>Record agreement with the stored assessment.</small>
                  </span>
                </label>


                <label className={`feedback-option ${feedback === "disagree" ? "selected" : ""}`}>
                  <input
                    type="radio"
                    name="doctor_feedback"
                    value="disagree"
                    checked={feedback === "disagree"}
                    onChange={() => setFeedback("disagree")}
                    disabled={assignment.assignment_status !== "ACCEPTED"}
                  />

                  <AlertCircle size={21} />

                  <span>
                    <strong>Disagree with assessment</strong>
                    <small>Provide the corrected urgency and clinical reason.</small>
                  </span>
                </label>

              </div>


              {feedback === "disagree" && (
                <div className="doctor-review-correction">

                  <label htmlFor="correctedUrgency">
                    Corrected urgency
                  </label>

                  <select
                    id="correctedUrgency"
                    value={correctedUrgency}
                    onChange={event => setCorrectedUrgency(event.target.value)}
                    required
                  >
                    <option value="">Select corrected urgency</option>

                    {URGENCY_LEVELS.map(level => (
                      <option value={level} key={level}>
                        {level}
                      </option>
                    ))}

                  </select>


                  <label htmlFor="correctionReason">
                    Clinical correction reason
                  </label>

                  <textarea
                    id="correctionReason"
                    value={correctionReason}
                    onChange={event => setCorrectionReason(event.target.value)}
                    rows={5}
                    maxLength={3000}
                    placeholder="Document the clinical reason for your correction."
                    required
                  />

                </div>
              )}


              <button
                type="submit"
                className="doctor-review-submit"
                disabled={
                  submitting ||
                  assignment.assignment_status !== "ACCEPTED"
                }
              >
                {submitting ? (
                  <>
                    <RefreshCw size={17} />
                    Saving feedback...
                  </>
                ) : (
                  <>
                    <CheckCircle size={17} />
                    Submit clinical feedback
                  </>
                )}
              </button>

            </form>

          </section>
        )}


        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <Clock size={21} />
            <h2>Previous Doctor Feedback</h2>
          </div>

          {history.length === 0 ? (
            <p className="doctor-review-empty">
              No previous feedback records available.
            </p>
          ) : (
            <div className="feedback-history-list">

              {history.map(item => (
                <article
                  className="feedback-history-item"
                  key={item.id}
                >

                  <div className="history-item-top">
                    <strong>
                      {formatValue(item.doctor_feedback).toUpperCase()}
                    </strong>

                    <span>{formatDate(item.reviewed_at)}</span>
                  </div>

                  <p>
                    <b>Corrected urgency:</b>{" "}
                    {formatValue(item.corrected_urgency)}
                  </p>

                  <p>
                    <b>Correction reason:</b>{" "}
                    {formatValue(item.correction_reason)}
                  </p>

                  <p>
                    <b>Doctor ID:</b>{" "}
                    {formatValue(item.doctor_id)}
                  </p>

                </article>
              ))}

            </div>
          )}

        </section>


        <p className="doctor-review-disclaimer">
          IntelliTriage supports clinical decision-making. It does not
          replace professional medical judgement.
        </p>

      </main>
    </div>
  );
}
