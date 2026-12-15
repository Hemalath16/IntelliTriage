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
import ResearchDemonstrationMode from "./ResearchDemonstrationMode";

function slugifyPresentation(value) {
  return String(value || "").trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
}

function specialityGroupKey(group) {
  return slugifyPresentation(group?.speciality || group?.candidate_keys?.[0] || "unknown_speciality");
}

function specialityGroupLabel(group) {
  if (group?.routing_tier === "PRIMARY") return "Primary speciality";
  if (group?.routing_tier === "SECONDARY") return "Secondary speciality";
  if (group?.routing_tier === "TIED_PRIMARY_REVIEW") return "Priority review required";
  if (group?.routing_tier === "REQUIRES_MAPPING_REVIEW") return "Mapping review required";
  if (group?.routing_tier === "REQUIRES_CLINICAL_PRIORITY_REVIEW") return "Clinical priority review required";
  return group?.recommendation_status || "Speciality recommendation";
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

export default function NurseMlPredictionPanel({ patientId, visitId, assessmentId }) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const [symptoms, setSymptoms] = useState([]);
  const [observations, setObservations] = useState([]);
  const [vitals, setVitals] = useState(null);
  const [contextLoading, setContextLoading] = useState(true);
  const [contextError, setContextError] = useState("");
  const [result, setResult] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [routingResult, setRoutingResult] = useState(null);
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
    const timerId = window.setTimeout(() => {
      void loadContext();
    }, 0);
    return () => window.clearTimeout(timerId);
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
    setRoutingResult(null);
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
      if (!candidates.length) {
        setRoutingResult({
          recommendation_status: "NO_PREDICTION_CANDIDATES",
          recommendation_groups: [],
          candidate_results: [],
        });
        setRecommendations([]);
      } else {
        const batchCandidates = candidates
          .map((candidate) => ({
            presentation_key: slugifyPresentation(candidate.condition),
            display_name: candidate.condition,
          }))
          .filter((candidate) => candidate.presentation_key);

        try {
          const routing = await apiRequest("/api/nurse/doctor-recommendations/batch", {
            method: "POST",
            accessToken: token,
            body: { candidates: batchCandidates },
          });
          setRoutingResult(routing);
          setRecommendations(Array.isArray(routing.recommendation_groups) ? routing.recommendation_groups : []);
        } catch (routingError) {
          setRoutingResult({ recommendation_status: "LOOKUP_FAILED", recommendation_groups: [], candidate_results: [] });
          setRecommendations([]);
          setError(`Prediction was saved, but speciality routing could not be loaded: ${routingError.message || "Please refresh and try again."}`);
        }
      }
      await loadContext();
    } catch (err) {
      setError(err.message || "Unable to generate the research prediction.");
    } finally {
      setBusy(false);
    }
  };

  const requestAssignment = async (recommendation) => {
    const groupKey = specialityGroupKey(recommendation);
    const doctorUserId = selectedDoctors[groupKey];
    const presentationKey = recommendation.candidate_keys?.[0];
    if (!doctorUserId) {
      setError(`Select an available doctor for ${recommendation.speciality}.`);
      return;
    }
    if (!presentationKey) {
      setError("This speciality group has no mapped presentation key and cannot be assigned.");
      return;
    }
    if (recommendation.routing_tier === "REQUIRES_MAPPING_REVIEW") {
      setError("This speciality group requires an approved mapping before assignment.");
      return;
    }

    setAssigningKey(groupKey);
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
          presentation_key: presentationKey,
          presentation_keys: recommendation.candidate_keys,
        },
      });
      setMessage(`Assignment request sent to ${recommendation.speciality}. The doctor must accept it.`);
      setRecommendations((items) => items.map((item) => specialityGroupKey(item) === groupKey ? { ...item, assignment_requested: true } : item));
    } catch (err) {
      setError(err.message || "Unable to request the doctor assignment. Refresh availability and try again.");
    } finally {
      setAssigningKey("");
    }
  };

  const candidates = result?.prediction_output || [];
  const vitalEntries = useMemo(() => [
    ["Temperature", vitals?.temperature, "Â°C"],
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
              <strong>Grouped speciality recommendations and available doctors</strong>
              <small>All prediction candidates are sent together. Repeated approved specialities are consolidated into one group.</small>
            </div>
          </div>

          {routingResult?.routing_note && (
            <div className="ml-integration-warning" role="note">
              <AlertTriangle size={17} /> {routingResult.routing_note}
            </div>
          )}

          {routingResult?.priority_decision === "REQUIRES_CLINICAL_PRIORITY_REVIEW" && (
            <div className="ml-integration-message error" role="status">
              Clinical priority records are incomplete. Speciality groups are shown, but the system has not selected a primary speciality.
            </div>
          )}
          {routingResult?.priority_decision === "TIED_APPROVED_PRIORITY_REQUIRES_CLINICAL_REVIEW" && (
            <div className="ml-integration-message error" role="status">
              More than one speciality shares the highest approved priority. A qualified clinician must review the routing before assignment.
            </div>
          )}
          {routingResult?.mapping_completeness === "PARTIAL" && (
            <div className="ml-integration-message error" role="status">
              Some prediction candidates do not have approved speciality mappings. Review the unmapped candidates below.
            </div>
          )}

          {routingResult?.primary_recommendation && (
            <div className="ml-integration-message success" role="status">
              Primary speciality: <strong>{routingResult.primary_recommendation.speciality}</strong>
            </div>
          )}

          {(routingResult?.candidate_results || []).some((candidate) => candidate.mapping_status !== "APPROVED") && (
            <article className="ml-doctor-recommendation">
              <div className="ml-doctor-recommendation-title">
                <strong>Prediction candidates requiring mapping review</strong>
                <span>Not eligible for automatic doctor assignment</span>
              </div>
              {(routingResult.candidate_results || [])
                .filter((candidate) => candidate.mapping_status !== "APPROVED")
                .map((candidate) => (
                  <p className="ml-doctor-empty" key={candidate.presentation_key}>
                    {candidate.display_name || candidate.presentation_key}: {candidate.mapping_status}
                  </p>
                ))}
            </article>
          )}

          {recommendations.map((group) => {
            const groupKey = specialityGroupKey(group);
            const presentations = Array.isArray(group.presentations) ? group.presentations : [];
            const availableDoctors = Array.isArray(group.available_doctors) ? group.available_doctors : [];
            const otherDoctors = Array.isArray(group.other_doctors) ? group.other_doctors : [];
            const requiresMappingReview = group.routing_tier === "REQUIRES_MAPPING_REVIEW";
            const requiresPriorityReview = [
              "REQUIRES_CLINICAL_PRIORITY_REVIEW",
              "TIED_PRIMARY_REVIEW",
            ].includes(group.routing_tier);
            const spansMultipleDepartments = Array.isArray(group.departments) && group.departments.length > 1;
            return (
              <article className="ml-doctor-recommendation" key={groupKey}>
                <div className="ml-doctor-recommendation-title">
                  <strong>{group.speciality}</strong>
                  <span>{specialityGroupLabel(group)}</span>
                </div>
                <p className="ml-doctor-empty">
                  Department: {Array.isArray(group.departments) && group.departments.length ? group.departments.join(", ") : display(group.department)}
                </p>
                {presentations.length > 0 && (
                  <div className="ml-symptom-grid">
                    {presentations.map((candidate) => (
                      <article className="ml-symptom-card" key={candidate.presentation_key}>
                        <strong>{candidate.display_name}</strong>
                        {candidate.routing_priority != null && <span>Clinician-approved routing rank: {candidate.routing_priority}</span>}
                      </article>
                    ))}
                  </div>
                )}
                {group.assignment_requested ? (
                  <div className="ml-integration-message success"><CheckCircle2 size={16} /> Assignment request sent. Awaiting doctor response.</div>
                ) : availableDoctors.length > 0 ? (
                  <div className="ml-doctor-select-row">
                    <select
                      value={selectedDoctors[groupKey] || ""}
                      onChange={(event) => setSelectedDoctors((old) => ({ ...old, [groupKey]: event.target.value }))}
                    >
                      <option value="">Select an available doctor</option>
                      {availableDoctors.map((doctor) => (
                        <option key={doctor.user_id} value={doctor.user_id}>
                          {doctor.full_name} â€” {doctor.specialization}
                          {doctor.open_assignment_count > 0 ? ` (${doctor.open_assignment_count} active assignments)` : ""}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => requestAssignment(group)}
                      disabled={assigningKey === groupKey || requiresMappingReview || spansMultipleDepartments}
                    >
                      {assigningKey === groupKey ? "Sending..." : "Request assignment"}
                    </button>
                  </div>
                ) : (
                  <p className="ml-doctor-empty">No currently available doctor was found for this approved speciality.</p>
                )}
                {requiresMappingReview && (
                  <p className="ml-doctor-empty">An approved clinical mapping is required before this group can be assigned.</p>
                )}
                {requiresPriorityReview && (
                  <p className="ml-doctor-empty">No unique primary speciality has been determined. The nurse must follow the clinically approved workflow when choosing this speciality; ML scores are not used for priority.</p>
                )}
                {spansMultipleDepartments && (
                  <p className="ml-doctor-empty">This speciality group spans multiple departments. A department-specific clinical review is required before assignment.</p>
                )}
                {otherDoctors.length > 0 && (
                  <details className="ml-other-doctors">
                    <summary>Other matching doctors not currently available ({otherDoctors.length})</summary>
                    {otherDoctors.map((doctor) => (
                      <p key={doctor.user_id}>
                        {doctor.full_name}: {doctor.availability_status} â€” {doctor.routing_status || doctor.routing_note}
                      </p>
                    ))}
                  </details>
                )}
              </article>
            );
          })}
          {recommendations.length === 0 && (
            <p className="ml-doctor-empty">No approved speciality groups were returned for these prediction candidates.</p>
          )}
        </>
      )}
      <ResearchDemonstrationMode />
    </section>
  );
}
