
import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import BrandLogo from "../components/BrandLogo";
import ClinicalTriageResult from "../components/ClinicalTriageResult";
import PatientClinicalInformation from "../components/PatientClinicalInformation";
import { useDashboardNavigate } from "./dashboards/DashboardSectionContext";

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

const RESEARCH_FEEDBACK_LABELS = {
  CORRECT: "Agree",
  PARTIALLY_CORRECT: "Partially correct",
  INCORRECT: "Disagree",
};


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

function vitalValue(value, unit) {
  if (value === null || value === undefined || value === "") return "Not recorded";
  return `${value} ${unit}`;
}

function isMeaningfulAvpu(value) {
  return typeof value === "string" && ["A", "V", "P", "U"].includes(value.trim().toUpperCase());
}


export default function DoctorReview({ assignmentId: embeddedAssignmentId }) {
  const navigate = useDashboardNavigate();
  const { assignmentId: routeAssignmentId } = useParams();
  const assignmentId = embeddedAssignmentId || routeAssignmentId;

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [record, setRecord] = useState(null);
  const [researchFeedbackData, setResearchFeedbackData] = useState(null);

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
  const assignment = record?.assignment || {};
  const triage = record?.triage_assessment || null;
  const savedClinicalTriage = record?.triage_result_trace || triage;
  const savedClinicalTriageStatus = record?.triage_result_status || (
    error
      ? "UNAVAILABLE"
      : savedClinicalTriage
        ? "AVAILABLE"
        : "NOT_SAVED"
  );

  const symptoms = record?.symptoms || [];
  const vitals = record?.vital_signs || null;
  const observations = record?.clinical_observations || [];
  const history = record?.feedback_history || [];

  const patientName = (
    `${patient.first_name || ""} ${patient.last_name || ""}`.trim()
    || "Patient name unavailable"
  );
  const bloodPressure = vitals?.systolic_bp == null && vitals?.diastolic_bp == null
    ? "Not recorded"
    : `${vitals?.systolic_bp ?? "--"}/${vitals?.diastolic_bp ?? "--"} mmHg`;

  return (
    <div className="doctor-review-page">

      <header className="doctor-review-header">
        <BrandLogo className="workflow-header-brand" compactOnMobile />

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

        {record?.optional_warnings?.map((warning, index) => (
          <div className="doctor-review-alert" role="status" key={`${warning}-${index}`}>
            <AlertCircle size={19} />
            <span>{warning}</span>
          </div>
        ))}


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
              <span>Date of birth</span>
              <strong>{formatValue(patient.date_of_birth)}</strong>
            </div>

            <div>
              <span>Gender</span>
              <strong>{formatValue(patient.gender)}</strong>
            </div>

          </div>

        </section>

        {record?.patient && <PatientClinicalInformation
          key={`doctor-review-info-${patient.id || assignmentId}`}
          patientId={patient.id}
          value={patient}
        />}

        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <ClipboardCheck size={21} />
            <h2>Assignment Information</h2>
          </div>

          <div className="doctor-review-details">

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
              {record?.symptoms_status === "UNSCOPED_LEGACY_ASSIGNMENT"
                ? "This older assignment has no linked assessment session, so visit-level symptoms cannot be safely associated with it."
                : "No symptoms were recorded for this assessment session."}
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

          {vitals ? <div className="doctor-vitals-summary">
            <div><span>Heart rate</span><strong>{vitalValue(vitals.heart_rate, "bpm")}</strong></div>
            <div><span>Blood pressure</span><strong>{bloodPressure}</strong></div>
            <div><span>Temperature</span><strong>{vitalValue(vitals.temperature, "\u00b0C")}</strong></div>
            <div><span>Respiratory rate</span><strong>{vitalValue(vitals.respiratory_rate, "/min")}</strong></div>
            <div><span>Oxygen saturation</span><strong>{vitalValue(vitals.oxygen_saturation, "%")}</strong></div>
            {isMeaningfulAvpu(vitals.avpu) && <div><span>AVPU</span><strong>{vitals.avpu.trim().toUpperCase()}</strong></div>}
          </div> : <p className="doctor-review-empty">
            {record?.vital_signs_status === "UNSCOPED_LEGACY_ASSIGNMENT"
              ? "This older assignment has no linked assessment session, so visit-level vital signs cannot be safely associated with it."
              : "No vital-sign record was found for this assessment session."}
          </p>}
          {vitals?.recorded_at && <p className="doctor-vitals-recorded">Latest record | {formatDate(vitals.recorded_at)}</p>}

        </section>


        {observations.length > 0 && (
        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <ClipboardCheck size={21} />
            <h2>Structured Clinical Observations</h2>
          </div>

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

        </section>
        )}


        {triage && (
        <section className="doctor-review-card">

          <div className="doctor-review-card-heading">
            <ShieldCheck size={21} />
            <h2>AI Assessment Findings</h2>
          </div>

          <div className="doctor-review-findings">

              <article>
                <h3>Clinical classification status</h3>
                <p>{["DRAFT", "PENDING", "PENDING_CLINICAL_APPROVAL"].includes(String(triage.classification_status || "").toUpperCase())
                  ? "Draft — awaiting clinical approval"
                  : formatValue(triage.classification_status || "Status not recorded")}</p>
                <small>
                  {triage.classification_status === "APPROVED"
                    && triage.protocol_version
                    && triage.approval_reference
                    ? `Protocol ${triage.protocol_version} · Final urgency: ${formatValue(triage.urgency_level)}`
                    : "No final urgency is shown because this record has no verified protocol approval metadata."}
                </small>
              </article>

              {triage.possible_conditions && <article><h3>Possible conditions</h3><p>{formatValue(triage.possible_conditions)}</p></article>}

              {triage.red_flags && <article><h3>Red flags</h3><p>{formatValue(triage.red_flags)}</p></article>}

              {triage.explanation && <article><h3>Explanation</h3><p>{formatValue(triage.explanation)}</p></article>}

              {triage.missing_information && <article><h3>Missing information</h3><p>{formatValue(triage.missing_information)}</p></article>}

          </div>

        </section>
        )}
        <ClinicalTriageResult
          result={savedClinicalTriage}
          symptoms={symptoms}
          status={savedClinicalTriageStatus}
          showSymptoms={false}
          error={error}
          onRetry={loadRecord}
        />
        <DoctorDiseasePredictionFeedback
          assignmentId={assignmentId}
          onDataLoaded={setResearchFeedbackData}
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

          <h3>Research prediction feedback</h3>
          {researchFeedbackData?.error ? (
            <p className="doctor-review-empty" role="status">Research feedback history could not be loaded.</p>
          ) : !researchFeedbackData ? (
            <p className="doctor-review-empty">Loading feedback history…</p>
          ) : (researchFeedbackData.feedback_history || []).length === 0 ? (
            <p className="doctor-review-empty">No research prediction feedback is recorded for this assignment.</p>
          ) : (
            <div className="feedback-history-list">
              {(researchFeedbackData.feedback_history || []).map(item => (
                <article className="feedback-history-item" key={item.id}>
                  <div className="history-item-top">
                    <strong>{RESEARCH_FEEDBACK_LABELS[item.feedback_status] || "Feedback recorded"}</strong>
                    <span>{formatDate(item.created_at)}</span>
                  </div>
                  <p><b>Doctor:</b> {item.doctor_name || "Assigned doctor"}</p>
                  <p><b>Predicted condition:</b> {(researchFeedbackData.prediction?.prediction_output || []).map(candidate => candidate.condition).filter(Boolean).join(", ") || "Not recorded"}</p>
                  <p><b>Demonstration reference label:</b> {item.confirmed_diagnosis || "Not recorded"}</p>
                  {item.feedback_notes && <p><b>Comments:</b> {item.feedback_notes}</p>}
                </article>
              ))}
            </div>
          )}

          <h3>Clinical triage review feedback</h3>
          {record?.feedback_history_status === "UNAVAILABLE" ? (
            <p className="doctor-review-empty" role="status">Clinical triage feedback history could not be loaded.</p>
          ) : history.length === 0 ? (
            <p className="doctor-review-empty">No clinical triage feedback is recorded for this assessment.</p>
          ) : (
            <div className="feedback-history-list">
              {history.map(item => (
                <article className="feedback-history-item" key={item.id}>
                  <div className="history-item-top">
                    <strong>{formatValue(item.doctor_feedback).toUpperCase()}</strong>
                    <span>{formatDate(item.reviewed_at)}</span>
                  </div>
                  <p><b>Doctor:</b> {item.doctor_name || "Assigned doctor"}</p>
                  {item.corrected_urgency && <p><b>Corrected urgency:</b> {item.corrected_urgency}</p>}
                  {item.correction_reason && <p><b>Correction reason:</b> {item.correction_reason}</p>}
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
