import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  HeartPulse,
  Loader2,
  UserRound,
  ClipboardList,
  RefreshCw,
} from "lucide-react";
import { apiRequest } from "../services/api";
import "./MLPredictionIntegration.css";

function slugifyPresentation(value) {
  return String(value || "").trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
}

function display(value) {
  return value === null || value === undefined || value === "" ? "Not recorded" : String(value);
}

function latestVital(records) {
  if (!Array.isArray(records) || !records.length) return null;
  return [...records].sort((a, b) => new Date(b.recorded_at || 0) - new Date(a.recorded_at || 0))[0];
}

function formatObservationValue(item) {
  if (item.numeric_value !== null && item.numeric_value !== undefined) return `${item.numeric_value}${item.unit ? ` ${item.unit}` : ""}`;
  if (item.text_value) return item.text_value;
  if (item.boolean_value !== null && item.boolean_value !== undefined) return item.boolean_value ? "Yes" : "No";
  return item.status || "Not recorded";
}

function VitalCard({ label, value, unit }) {
  return <article className="ml-vital-card"><span>{label}</span><strong>{display(value)}{value !== null && value !== undefined && value !== "" && unit ? ` ${unit}` : ""}</strong></article>;
}

export default function NurseMlPredictionPanel({ patient, visit, patientId, visitId, assessmentId }) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const [symptoms, setSymptoms] = useState([]);
  const [observations, setObservations] = useState([]);
  const [vitals, setVitals] = useState(null);
  const [contextLoading, setContextLoading] = useState(true);
  const [contextError, setContextError] = useState("");
  const [result, setResult] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [selectedDoctors, setSelectedDoctors] = useState({});
  const [busy, setBusy] = useState(false);
  const [assigningKey, setAssigningKey] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadContext = useCallback(async () => {
    if (!visitId || !token) {
      setSymptoms([]);
      setObservations([]);
      setVitals(null);
      setContextLoading(false);
      return;
    }

    setContextLoading(true);
    setContextError("");
    const observationUrl = `/api/nurse/visits/${encodeURIComponent(visitId)}/observations${assessmentId ? `?assessment_id=${encodeURIComponent(assessmentId)}` : ""}`;
    const requests = await Promise.allSettled([
      apiRequest(`/api/clinical/visits/${encodeURIComponent(visitId)}/symptoms`, { accessToken: token }),
      apiRequest(`/api/nurse/visits/${encodeURIComponent(visitId)}/vitals`, { accessToken: token }),
      apiRequest(observationUrl, { accessToken: token }),
    ]);

    const contextMessages = [];
    if (requests[0].status === "fulfilled") setSymptoms(Array.isArray(requests[0].value?.symptoms) ? requests[0].value.symptoms : []);
    else { setSymptoms([]); contextMessages.push(`Symptoms: ${requests[0].reason?.message || "could not be loaded"}`); }

    if (requests[1].status === "fulfilled") setVitals(latestVital(requests[1].value?.vital_signs));
    else { setVitals(null); contextMessages.push(`Vital signs: ${requests[1].reason?.message || "could not be loaded"}`); }

    if (requests[2].status === "fulfilled") setObservations(Array.isArray(requests[2].value?.observations) ? requests[2].value.observations : []);
    else { setObservations([]); contextMessages.push(`Assessment details: ${requests[2].reason?.message || "could not be loaded"}`); }

    if (contextMessages.length) setContextError(contextMessages.join(" | "));
    setContextLoading(false);
  }, [visitId, assessmentId, token]);

  useEffect(() => {
    void loadContext();
  }, [loadContext]);

  const runPrediction = async () => {
    if (!patientId || !visitId) {
      setError("Select a patient and visit before requesting a prediction.");
      return;
    }
    if (!token) {
      setError("Your session has expired. Please sign in again.");
      return;
    }
    if (!symptoms.length) {
      setError("No saved symptoms were found for this visit. Complete Symptom Assessment first.");
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");
    setResult(null);
    setRecommendations([]);
    setSelectedDoctors({});

    try {
      const response = await apiRequest("/api/ml-demo/predict", {
        method: "POST",
        accessToken: token,
        body: { patient_id: patientId, visit_id: visitId, assessment_id: assessmentId || null },
      });
      setResult(response);
      setMessage("Research-only prediction saved to Supabase for this patient visit.");

      const candidates = Array.isArray(response.prediction_output) ? response.prediction_output : [];
      const matched = await Promise.all(candidates.map(async (candidate) => {
        const presentationKey = slugifyPresentation(candidate.condition);
        try {
          const rec = await apiRequest("/api/nurse/doctor-recommendations", {
            method: "POST",
            accessToken: token,
            body: { presentation_key: presentationKey },
          });
          return { ...rec, condition: candidate.condition, presentation_key: presentationKey };
        } catch (recommendationError) {
          return {
            condition: candidate.condition,
            presentation_key: presentationKey,
            recommendation_status: "LOOKUP_FAILED",
            message: recommendationError.message || "Unable to check doctor availability.",
            available_doctors: [],
            other_doctors: [],
          };
        }
      }));
      setRecommendations(matched);
      await loadContext();
    } catch (err) {
      setError(err.message || "Unable to generate the research prediction.");
    } finally {
      setBusy(false);
    }
  };

  const requestAssignment = async (recommendation) => {
    const doctorUserId = selectedDoctors[recommendation.presentation_key];
    if (!doctorUserId) {
      setError(`Select an available doctor for ${recommendation.condition}.`);
      return;
    }
    setAssigningKey(recommendation.presentation_key);
    setError("");
    setMessage("");
    try {
      await apiRequest("/api/nurse/doctor-assignments", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patientId,
          visit_id: visitId,
          assessment_id: assessmentId || null,
          doctor_user_id: doctorUserId,
          presentation_key: recommendation.presentation_key,
        },
      });
      setMessage(`Assignment request sent for ${recommendation.condition}. The doctor must accept it.`);
      setRecommendations((items) => items.map((item) => item.presentation_key === recommendation.presentation_key ? { ...item, assignment_requested: true } : item));
    } catch (err) {
      setError(err.message || "Unable to request the doctor assignment. Refresh availability and try again.");
    } finally {
      setAssigningKey("");
    }
  };

  const candidates = result?.prediction_output || [];
  const vitalEntries = useMemo(() => [
    ["Temperature", vitals?.temperature, "°C"],
    ["Heart rate", vitals?.heart_rate, "bpm"],
    ["Respiratory rate", vitals?.respiratory_rate, "/min"],
    ["Blood pressure", vitals?.systolic_bp != null || vitals?.diastolic_bp != null ? `${display(vitals?.systolic_bp)}/${display(vitals?.diastolic_bp)}` : null, "mmHg"],
    ["Oxygen saturation", vitals?.oxygen_saturation, "%"],
    ["AVPU", vitals?.avpu, ""],
  ], [vitals]);

  return (
    <section className="ml-integration-card ml-nurse-review-card">
      <div className="ml-integration-heading">
        <span className="ml-integration-step">02</span>
        <div>
          <h2>Patient clinical information</h2>
          <p>Reported symptoms, structured assessment and the latest vital-sign record for the selected visit.</p>
        </div>
        <button type="button" className="ml-history-refresh" onClick={loadContext} disabled={contextLoading}>
          <RefreshCw size={15} className={contextLoading ? "ml-spin" : ""} /> Refresh
        </button>
      </div>

      {contextError && <div className="ml-integration-message error" role="alert">Some clinical context could not be loaded: {contextError}</div>}

      <div className="ml-context-section">
        <div className="ml-context-title"><Activity size={17} /><h3>Symptoms recorded for this visit</h3></div>
        {contextLoading ? <p className="ml-doctor-empty">Loading symptoms...</p> : symptoms.length === 0 ? <p className="ml-doctor-empty">No saved symptoms. Complete the existing Symptom Assessment form first.</p> : (
          <div className="ml-symptom-grid">
            {symptoms.map((item, index) => (
              <article className="ml-symptom-card" key={`${item.symptom_name}-${index}`}>
                <strong>{display(item.symptom_name)}</strong>
                <span>Description: {display(item.description)}</span>
                <span>Duration: {display(item.duration)}</span>
                <span>Severity: {display(item.severity)}</span>
                <span>Onset: {display(item.onset_date)}</span>
              </article>
            ))}
          </div>
        )}
      </div>

      <div className="ml-context-section">
        <div className="ml-context-title"><ClipboardList size={17} /><h3>Structured assessment details</h3></div>
        {contextLoading ? <p className="ml-doctor-empty">Loading assessment details...</p> : observations.length === 0 ? <p className="ml-doctor-empty">No structured clinical observations recorded for this assessment.</p> : (
          <div className="ml-observation-grid">
            {observations.map((item, index) => (
              <article className="ml-observation-card" key={item.observation_id || `${item.observation_code}-${index}`}>
                <strong>{display(item.observation_name || item.observation_code)}</strong>
                <span>Status: {display(item.status)}</span>
                <span>Value: {formatObservationValue(item)}</span>
                {item.notes && <span>Note: {item.notes}</span>}
              </article>
            ))}
          </div>
        )}
      </div>

      <div className="ml-context-section">
        <div className="ml-context-title"><HeartPulse size={17} /><h3>Latest vital signs</h3></div>
        {contextLoading ? <p className="ml-doctor-empty">Loading vital signs...</p> : !vitals ? <p className="ml-doctor-empty">No vital-sign record found for this visit.</p> : (
          <>
            <div className="ml-vital-grid">
              {vitalEntries.map(([label, value, unit]) => <VitalCard key={label} label={label} value={value} unit={unit} />)}
            </div>
            <p className="ml-context-timestamp">Recorded: {display(vitals.recorded_at)}</p>
          </>
        )}
      </div>

      <div className="ml-integration-divider" />
      <div className="ml-integration-heading">
        <span className="ml-integration-step">03</span>
        <div>
          <h2>Research-only disease prediction</h2>
          <p>Only mapped symptom names are model inputs. Descriptions and vital signs are displayed as clinician context, not model inputs.</p>
        </div>
      </div>
      <div className="ml-integration-warning" role="note">
        <AlertTriangle size={18} />
        <span>Research demonstration only. Candidates are not diagnoses. Model scores are not calibrated probabilities and must not determine urgency, treatment or patient disposition.</span>
      </div>

      {error && <div className="ml-integration-message error" role="alert">{error}</div>}
      {message && <div className="ml-integration-message success" role="status"><CheckCircle2 size={16} /> {message}</div>}

      <button type="button" className="ml-integration-primary" onClick={runPrediction} disabled={busy || contextLoading || !patientId || !visitId || symptoms.length === 0}>
        {busy ? <><Loader2 className="ml-spin" size={17} /> Generating prediction...</> : <><Activity size={17} /> Generate prediction from saved symptoms</>}
      </button>

      {result && (
        <>
          <div className="ml-integration-meta">
            <span>Model: <strong>{result.model_version}</strong></span>
            <span>Mode: <strong>{result.mode || "RESEARCH_ONLY"}</strong></span>
            <span>Recognized symptoms: <strong>{(result.recognized_symptoms || []).join(", ") || "None"}</strong></span>
            {(result.unmapped_symptoms || []).length > 0 && <span>Not mapped to model vocabulary: <strong>{result.unmapped_symptoms.join(", ")}</strong></span>}
          </div>

          <div className="ml-candidate-list">
            {candidates.map((item, index) => (
              <article className="ml-candidate" key={`${item.condition}-${index}`}>
                <div><small>Candidate {index + 1}</small><strong>{item.condition}</strong></div>
                <span>Model score: {Number(item.model_score).toFixed(3)}</span>
              </article>
            ))}
          </div>

          <div className="ml-integration-warning">
            <AlertTriangle size={17} /> Model scores are ranking scores, not calibrated disease probabilities. Clinical interpretation remains with qualified staff.
          </div>

          <div className="ml-availability-heading">
            <UserRound size={18} />
            <div>
              <strong>Mapped speciality and currently available doctors</strong>
              <small>Only active, clinician-approved speciality mappings and approved doctors marked available during an active schedule are shown.</small>
            </div>
          </div>

          {recommendations.map((item) => (
            <article className="ml-doctor-recommendation" key={item.presentation_key}>
              <div className="ml-doctor-recommendation-title">
                <strong>{item.condition}</strong>
                <span>{item.mapping?.speciality || (item.recommendation_status === "AWAITING_CLINICAL_MAPPING" ? "Awaiting approved speciality mapping" : item.recommendation_status)}</span>
              </div>
              {item.assignment_requested ? (
                <div className="ml-integration-message success"><CheckCircle2 size={16} /> Assignment request sent. Awaiting doctor response.</div>
              ) : item.available_doctors?.length ? (
                <div className="ml-doctor-select-row">
                  <select value={selectedDoctors[item.presentation_key] || ""} onChange={(event) => setSelectedDoctors((old) => ({ ...old, [item.presentation_key]: event.target.value }))}>
                    <option value="">Select an available doctor</option>
                    {item.available_doctors.map((doctor) => <option key={doctor.user_id} value={doctor.user_id}>{doctor.full_name} — {doctor.specialization}</option>)}
                  </select>
                  <button type="button" onClick={() => requestAssignment(item)} disabled={assigningKey === item.presentation_key}>
                    {assigningKey === item.presentation_key ? "Sending..." : "Request assignment"}
                  </button>
                </div>
              ) : (
                <p className="ml-doctor-empty">{item.message || "No currently available doctor was found for this approved speciality."}</p>
              )}
              {item.other_doctors?.length > 0 && (
                <details className="ml-other-doctors"><summary>Other matching doctors not currently available ({item.other_doctors.length})</summary>{item.other_doctors.map((doctor) => <p key={doctor.user_id}>{doctor.full_name}: {doctor.availability_status} — {doctor.routing_note}</p>)}</details>
              )}
            </article>
          ))}
          {recommendations.length === 0 && <p className="ml-doctor-empty">Doctor speciality recommendations have not been requested yet.</p>}
        </>
      )}
    </section>
  );
}
