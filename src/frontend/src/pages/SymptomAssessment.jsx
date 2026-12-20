import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  FileText,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Users,
} from "lucide-react";

import DashboardLayout from "./dashboards/DashboardLayout";
import NurseMlPredictionPanel from "../components/NurseMlPredictionPanel";
import { apiRequest } from "../services/api";
import "./NurseClinicalReview.css";
import "../components/MLPredictionIntegration.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patients", icon: Users, path: "/registered-patients" },
  { name: "Create Visit", icon: CalendarDays, path: "/create-visit" },
  { name: "Medical History", icon: FileText, path: "/medical-history" },
  { name: "Assessment History", icon: ShieldCheck, path: "/assessment-history" },
];

// This is the existing observation catalogue. It describes structured
// clinical observations; it does not independently assign a diagnosis.
const OBSERVATION_CATALOG = [
  { value: "unresponsive", label: "Unresponsive", group: "RED criteria" },
  { value: "stridor", label: "Stridor", group: "RED criteria" },
  { value: "respiratory_distress", label: "Respiratory distress", group: "RED criteria" },
  { value: "central_cyanosis", label: "Central cyanosis", group: "RED criteria" },
  { value: "weak_fast_pulse", label: "Weak and fast pulse", group: "RED criteria" },
  { value: "heavy_bleeding", label: "Heavy bleeding", group: "RED criteria" },
  { value: "active_convulsions", label: "Active convulsions", group: "RED criteria" },
  { value: "hypoglycaemia", label: "Hypoglycaemia", group: "RED criteria" },
  { value: "high_risk_trauma", label: "High-risk trauma", group: "RED criteria" },
  { value: "poisoning_ingestion_or_dangerous_chemical_exposure", label: "Poisoning / dangerous chemical exposure", group: "RED criteria" },
  { value: "threatened_limb", label: "Threatened limb", group: "RED criteria" },
  { value: "snake_bite", label: "Snake bite", group: "RED criteria" },
  { value: "ecg_acute_ischaemia", label: "ECG with acute ischaemia, if done", group: "RED criteria" },
  { value: "violent_or_aggressive", label: "Violent or aggressive behaviour", group: "RED criteria" },
  { value: "acute_chest_pain", label: "Acute chest pain", group: "RED criteria" },
  { value: "acute_abdominal_pain", label: "Acute abdominal pain", group: "RED criteria" },
  { value: "capillary_refill_time", label: "Capillary refill time", group: "RED criteria", value_type: "NUMERIC", unit: "seconds" },

  { value: "mouth_throat_neck_swelling", label: "Mouth, throat or neck swelling", group: "YELLOW criteria" },
  { value: "wheezing", label: "Wheezing", group: "YELLOW criteria" },
  { value: "vomits_everything", label: "Vomits everything", group: "YELLOW criteria" },
  { value: "ongoing_diarrhoea", label: "Ongoing diarrhoea", group: "YELLOW criteria" },
  { value: "unable_to_feed_or_drink", label: "Unable to feed or drink", group: "YELLOW criteria" },
  { value: "severe_pallor", label: "Severe pallor", group: "YELLOW criteria" },
  { value: "ongoing_bleeding", label: "Ongoing bleeding", group: "YELLOW criteria" },
  { value: "recent_fainting", label: "Recent fainting", group: "YELLOW criteria" },
  { value: "altered_mental_status_or_agitation", label: "Altered mental status or agitation", group: "YELLOW criteria" },
  { value: "acute_general_weakness", label: "Acute general weakness", group: "YELLOW criteria" },
  { value: "acute_focal_neurologic_complaint", label: "Acute focal neurological complaint", group: "YELLOW criteria" },
  { value: "acute_visual_disturbance", label: "Acute visual disturbance", group: "YELLOW criteria" },
  { value: "severe_pain", label: "Severe pain", group: "YELLOW criteria" },
  { value: "new_rash_worsening_or_peeling", label: "New worsening rash or peeling", group: "YELLOW criteria" },
  { value: "visible_acute_limb_deformity", label: "Visible acute limb deformity", group: "YELLOW criteria" },
  { value: "open_fracture", label: "Open fracture", group: "YELLOW criteria" },
  { value: "suspected_dislocation", label: "Suspected dislocation", group: "YELLOW criteria" },
  { value: "other_trauma_or_burns", label: "Other trauma or burns", group: "YELLOW criteria" },
  { value: "urgent_surgical_diagnosis", label: "Diagnosis requiring urgent surgery", group: "YELLOW criteria" },
  { value: "sexual_assault", label: "Sexual assault", group: "YELLOW criteria" },
  { value: "acute_testicular_scrotal_pain_or_priapism", label: "Acute testicular / scrotal pain or priapism", group: "YELLOW criteria" },
  { value: "unable_to_pass_urine", label: "Unable to pass urine", group: "YELLOW criteria" },
  { value: "time_sensitive_prophylaxis_exposure", label: "Time-sensitive prophylaxis exposure", group: "YELLOW criteria" },
  { value: "pregnancy_referred_for_complications", label: "Pregnancy referred for complications", group: "YELLOW criteria" },

  { value: "altered_mental_status", label: "Altered mental status", group: "Combined disability criteria" },
  { value: "stiff_neck", label: "Stiff neck", group: "Combined disability criteria" },
  { value: "hypothermia_or_fever", label: "Hypothermia or fever", group: "Combined disability criteria" },
  { value: "headache", label: "Headache", group: "Combined disability criteria" },

  { value: "pregnancy_heavy_bleeding", label: "Pregnancy with heavy bleeding", group: "Pregnancy criteria" },
  { value: "pregnancy_severe_abdominal_pain", label: "Pregnancy with severe abdominal pain", group: "Pregnancy criteria" },
  { value: "pregnancy_seizures_or_altered_mental_status", label: "Pregnancy with seizures / altered mental status", group: "Pregnancy criteria" },
  { value: "pregnancy_severe_headache", label: "Pregnancy with severe headache", group: "Pregnancy criteria" },
  { value: "pregnancy_visual_changes", label: "Pregnancy with visual changes", group: "Pregnancy criteria" },
  { value: "pregnancy_active_labour", label: "Pregnancy with active labour", group: "Pregnancy criteria" },
  { value: "pregnancy_trauma", label: "Pregnancy with trauma", group: "Pregnancy criteria" },
];

const STATUS_OPTIONS = [
  { value: "YES", label: "Yes", background: "#16805b" },
  { value: "NO", label: "No", background: "#647783" },
  { value: "UNKNOWN", label: "Unknown", background: "#b7791f" },
  { value: "NOT_ASSESSED", label: "Not assessed", background: "#536b7a" },
];

function createAssessmentId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  // Fallback for older browsers; modern supported browsers use randomUUID().
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
    const random = Math.floor(Math.random() * 16);


  return (char === "x" ? random : (random & 0x3) | 0x8).toString(16);
  });
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Not recorded" : date.toLocaleString("en-IN");
}

function getPatientName(patient) {
  return `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() || "Patient name unavailable";
}

function displayStatus(value) {
  return value ? String(value).replaceAll("_", " ") : "Not provided";
}


export default function SymptomAssessment() {
  const navigate = useNavigate();
  const location = useLocation();
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const initialPatient = location.state?.patient || null;
  const initialVisitId = location.state?.visit_id || location.state?.visit?.id || "";

  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);
  const [patientId, setPatientId] = useState(initialPatient?.id || "");
  const [visitId, setVisitId] = useState(initialVisitId);
  const routeSessionId = location.state?.assessment_session_id || location.state?.assessment_id;
  const [assessmentId, setAssessmentId] = useState(routeSessionId || createAssessmentId());
  const [sessionRegistered, setSessionRegistered] = useState(Boolean(routeSessionId));
  const [sessionMetadata, setSessionMetadata] = useState(null);
  const [sessionResolved, setSessionResolved] = useState(Boolean(routeSessionId));
  const resumeAttemptRef = useRef("");

  const [observations, setObservations] = useState([]);
  const [savedObservationCount, setSavedObservationCount] = useState(0);
  const [draft, setDraft] = useState({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });

  const [observationsSaved, setObservationsSaved] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadData = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");
    const results = await Promise.allSettled([
      apiRequest("/api/nurse/patients", { accessToken: token }),
      apiRequest("/api/nurse/visits", { accessToken: token }),
    ]);

    if (results[0].status === "fulfilled") {
      setPatients(Array.isArray(results[0].value?.patients) ? results[0].value.patients : []);
    } else {
      setError(results[0].reason?.message || "Unable to load patients.");
    }

    if (results[1].status === "fulfilled") {
      setVisits(Array.isArray(results[1].value?.visits) ? results[1].value.visits : []);
    } else {
      setError((current) => [current, results[1].reason?.message || "Unable to load visits."].filter(Boolean).join(" "));
    }

    const authError = results.find((item) => item.status === "rejected" && [401, 403].includes(item.reason?.status));
    if (authError) {
      sessionStorage.removeItem("intellitriage_access_token");
      sessionStorage.removeItem("intellitriage_refresh_token");
      sessionStorage.removeItem("intellitriage_staff");
      navigate("/login", { replace: true });
    }
    setLoading(false);
  }, [token, navigate]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => void loadData(), 0);
    return () => window.clearTimeout(timeoutId);
  }, [loadData]);

  useEffect(() => {
    const routeAssessmentId = location.state?.assessment_session_id || location.state?.assessment_id;
    if (
      !token || loading || !patientId || !visitId || !routeAssessmentId
      || assessmentId !== routeAssessmentId
    ) {
      return undefined;
    }

    let active = true;
    const restoreAssessmentObservations = async () => {
      try {
        const response = await apiRequest(
          `/api/nurse/visits/${encodeURIComponent(visitId)}/observations?assessment_id=${encodeURIComponent(assessmentId)}`,
          { accessToken: token }
        );
        if (!active) return;
        if (
          String(response?.visit_id || "").toLowerCase() !== String(visitId).toLowerCase()
          || String(response?.assessment_id || "").toLowerCase() !== String(assessmentId).toLowerCase()
        ) {
          throw new Error("Saved observations did not match the selected visit and assessment session.");
        }

        const savedObservations = (Array.isArray(response?.observations) ? response.observations : [])
          .filter((item) => (
            item?.observation_code
            && String(item.visit_id || "").toLowerCase() === String(visitId).toLowerCase()
            && String(item.assessment_id || "").toLowerCase() === String(assessmentId).toLowerCase()
          ))
          .map((item) => ({
            observation_code: item.observation_code,
            observation_name: item.observation_name || item.observation_code,
            value_type: item.value_type || "BOOLEAN",
            status: item.status || "UNKNOWN",
            boolean_value: item.boolean_value,
            numeric_value: item.numeric_value,
            text_value: item.text_value,
            unit: item.unit || null,
            notes: item.notes || null,
          }));

        setObservations(savedObservations);
        setSavedObservationCount(savedObservations.length);
        setObservationsSaved(savedObservations.length > 0);
      } catch (err) {
        if (active) setError(err?.message || "Unable to restore observations for this assessment session.");
      }
    };

    void restoreAssessmentObservations();
    return () => { active = false; };
  }, [token, loading, patientId, visitId, assessmentId, location.state?.assessment_id, location.state?.assessment_session_id]);

  useEffect(() => {
    const visitKey = `${patientId}:${visitId}`;
    if (!token || loading || !patientId || !visitId) {
      return undefined;
    }
    if ((location.state?.assessment_session_id || location.state?.assessment_id) && assessmentId === (location.state.assessment_session_id || location.state.assessment_id)) {
      return undefined;
    }
    if (sessionRegistered || observations.length || resumeAttemptRef.current === visitKey) {
      return undefined;
    }

    resumeAttemptRef.current = visitKey;
    setSessionResolved(false);
    let active = true;

    const resumeOpenSession = async () => {
      try {
        const response = await apiRequest(
          `/api/triage/assessment-sessions/latest?patient_id=${encodeURIComponent(patientId)}&visit_id=${encodeURIComponent(visitId)}`,
          { accessToken: token }
        );
        const session = response?.assessment_session;
        if (!active || !session?.id) return;

        const savedObservations = (Array.isArray(response?.observations) ? response.observations : [])
          .filter((item) => item && item.observation_code)
          .map((item) => ({
            observation_code: item.observation_code,
            observation_name: item.observation_name || item.observation_code,
            value_type: item.value_type || "BOOLEAN",
            status: item.status || "UNKNOWN",
            boolean_value: item.boolean_value,
            numeric_value: item.numeric_value,
            text_value: item.text_value,
            unit: item.unit || null,
            notes: item.notes || null,
          }));

        setAssessmentId(session.id);
        setSessionRegistered(true);
        setSessionMetadata(session);
        setObservations(savedObservations);
        setSavedObservationCount(savedObservations.length);
        setObservationsSaved(savedObservations.length > 0);
        setMessage(savedObservations.length
          ? "Resumed the open assessment session and restored its saved observations."
          : "Resumed the open assessment session.");
      } catch (err) {
        if (active) {
          setError(err?.message || "Unable to check for a saved assessment session.");
        }
      } finally {
        if (active) setSessionResolved(true);
      }
    };

    void resumeOpenSession();
    return () => { active = false; };
  }, [
    token,
    loading,
    patientId,
    visitId,
    assessmentId,
    location.state?.assessment_id,
    location.state?.assessment_session_id,
    sessionRegistered,
    observations.length,
  ]);

  const patientVisits = useMemo(
    () => visits.filter((visit) => String(visit.patient_id) === String(patientId)),
    [visits, patientId]
  );
  const selectedPatient = patients.find((patient) => String(patient.id) === String(patientId)) || initialPatient;
  const selectedVisit = patientVisits.find((visit) => String(visit.id) === String(visitId)) || location.state?.visit || null;
  const selectedDefinition = OBSERVATION_CATALOG.find((item) => item.value === draft.code);

  const resetSession = (nextPatientId, nextVisitId) => {
    resumeAttemptRef.current = "";
    setPatientId(nextPatientId);
    setVisitId(nextVisitId);
    setAssessmentId(createAssessmentId());
    setSessionRegistered(false);
    setSessionMetadata(null);
    setSessionResolved(false);
    setObservations([]);
    setSavedObservationCount(0);
    setObservationsSaved(false);
    setError("");
    setMessage("");
    setDraft({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });
  };

  const addObservation = () => {
    const definition = OBSERVATION_CATALOG.find((item) => item.value === draft.code);
    if (!definition) {
      setError("Select an observation.");
      return;
    }
    if (observations.some((item) => item.observation_code === definition.value)) {
      setError("This observation is already in this assessment session.");
      return;
    }

    const valueType = definition.value_type || "BOOLEAN";
    const item = {
      observation_code: definition.value,
      observation_name: definition.label,
      value_type: valueType,
      status: draft.status,
      unit: definition.unit || null,
      notes: draft.notes.trim() || null,
    };

    if (valueType === "BOOLEAN" && ["YES", "NO"].includes(draft.status)) {
      item.boolean_value = draft.status === "YES";
    }

    if (valueType === "NUMERIC" && draft.status === "YES") {
      const numericValue = Number(draft.value);
      if (draft.value === "" || !Number.isFinite(numericValue)) {
        setError("Enter a valid measured numeric value.");
        return;
      }
      item.numeric_value = numericValue;
    }

    setObservations((current) => [...current, item]);
    setSessionResolved(true);
    setDraft({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });
    setObservationsSaved(false);
    setError("");
    setMessage("");
  };

  const saveObservationsAndContinue = async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    if (!patientId || !visitId) {
      setError("Select a patient and visit first.");
      return;
    }
    if (!observations.length) {
      setError("Add at least one clinical observation.");
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");
    setObservationsSaved(false);

    try {
      if (!sessionRegistered) {
        const sessionResponse = await apiRequest("/api/triage/assessment-sessions", {
          method: "POST",
          accessToken: token,
          body: {
            patient_id: patientId,
            visit_id: visitId,
            assessment_session_id: assessmentId,
          },
        });
        setSessionRegistered(true);
        setSessionResolved(true);
        setSessionMetadata(sessionResponse?.assessment_session || null);
      }

      if (observations.length > savedObservationCount) {
        const unsaved = observations.slice(savedObservationCount);
        await apiRequest(`/api/nurse/visits/${encodeURIComponent(visitId)}/observations`, {
          method: "POST",
          accessToken: token,
          body: { assessment_id: assessmentId, observations: unsaved },
        });
        setSavedObservationCount(observations.length);
      }

      setObservationsSaved(true);
      setMessage("Observations saved to this assessment session. Disease prediction remains separate from provisional triage review.");
    } catch (err) {
      console.error("SAVE CLINICAL OBSERVATIONS ERROR:", err);
      setError(err?.message || "Unable to save clinical observations.");
    } finally {
      setBusy(false);
    }
  };

    const structuredObservationsSection = (
        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">03</span>
            <div>
              <h2>Structured clinical observations</h2>
              <p>Record factual findings. Unknown and Not assessed remain separate states.</p>
            </div>
          </div>

          <div className="nurse-observation-form">
            <label className="nurse-observation-full">
              Observation
              <select value={draft.code} onChange={(event) => setDraft((old) => ({ ...old, code: event.target.value, value: "" }))}>
                <option value="">Select observation</option>
                {[...new Set(OBSERVATION_CATALOG.map((item) => item.group))].map((group) => (
                  <optgroup label={group} key={group}>
                    {OBSERVATION_CATALOG.filter((item) => item.group === group).map((item) => (
                      <option key={item.value} value={item.value}>{item.label}</option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </label>

            <div className="nurse-observation-full">
              <span className="nurse-field-label">Observed status</span>
              <div className="nurse-observation-status-toggles" role="group" aria-label="Observed status">
                {STATUS_OPTIONS.map((item) => {
                  const selected = draft.status === item.value;
                  return (
                    <button
                      type="button"
                      key={item.value}
                      className={`nurse-observation-toggle ${item.value.toLowerCase().replace("_", "-")} ${selected ? "selected" : ""}`}
                      aria-pressed={selected}
                      style={{
                        appearance: "none",
                        WebkitAppearance: "none",
                        display: "inline-flex",
                        alignItems: "center",
                        justifyContent: "center",
                        minHeight: "42px",
                        minWidth: "115px",
                        padding: "10px 17px",
                        border: selected ? `2px solid ${item.background}` : "1px solid #d9e4e8",
                        borderRadius: "9px",
                        backgroundColor: selected ? item.background : "#ffffff",
                        color: selected ? "#ffffff" : "#4f6876",
                        fontFamily: "inherit",
                        fontSize: "13px",
                        fontWeight: 750,
                        lineHeight: 1.3,
                        cursor: "pointer",
                        boxShadow: selected ? "0 2px 7px rgba(2,45,72,0.15)" : "none",
                        transition: "background-color 0.18s, border-color 0.18s",
                      }}
                      onClick={() => setDraft((old) => ({ ...old, status: item.value, value: "" }))}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {selectedDefinition?.value_type === "NUMERIC" && draft.status === "YES" && (
              <label>
                Measured value ({selectedDefinition.unit})
                <input type="number" step="any" value={draft.value} onChange={(event) => setDraft((old) => ({ ...old, value: event.target.value }))} />
              </label>
            )}

            <label className="nurse-observation-full">
              Factual note (optional)
              <input value={draft.notes} maxLength={500} onChange={(event) => setDraft((old) => ({ ...old, notes: event.target.value }))} placeholder="Record factual observations only" />
            </label>

            <button type="button" className="nurse-add-observation" onClick={addObservation} disabled={!visitId || busy}>
              <Plus size={17} /> Add observation
            </button>
          </div>

          <div className="nurse-observation-list">
            {observations.length === 0 ? (
              <div className="nurse-observation-empty">No observations added yet.</div>
            ) : observations.map((item, index) => {
              const definition = OBSERVATION_CATALOG.find((entry) => entry.value === item.observation_code);
              return (
                <article key={`${item.observation_code}-${index}`}>
                  <div>
                    <strong>{definition?.label || item.observation_name}</strong>
                    <small>{item.status}{item.numeric_value !== undefined ? ` — ${item.numeric_value} ${item.unit || ""}` : ""}</small>
                  </div>
                  <button
                    type="button"
                    disabled={index < savedObservationCount || busy}
                    onClick={() => {
                      setObservations((current) => current.filter((_, rowIndex) => rowIndex !== index));
                      setObservationsSaved(false);
                    }}
                    aria-label="Remove unsaved observation"
                  >
                    <Trash2 size={16} />
                  </button>
                </article>
              );
            })}
          </div>

          <div className="nurse-review-actions">
            <span>{savedObservationCount} of {observations.length} saved</span>
            <button type="button" className="nurse-evaluate-button" onClick={saveObservationsAndContinue} disabled={busy || loading || !patientId || !visitId || observations.length === 0}>
              {busy ? <RefreshCw size={17} /> : <CheckCircle2 size={17} />}
              {busy ? "Saving observations..." : "Save observations and continue"}
            </button>
          </div>
        </section>
  );

  return (
    <DashboardLayout role="Nurse" staffName="Nurse" menuItems={MENU}>
      <div className="nurse-review-page">
        <header className="nurse-review-hero">
          <div>
            <span>INTELLITRIAGE / NURSE WORKSPACE</span>
            <h1>Clinical Assessment & Disease Prediction</h1>
            <p>Save structured clinical observations to review draft rule findings, then generate the separate research-only disease prediction. Draft rules do not assign a final triage colour; doctor recommendations require approved clinical mappings.</p>
          </div>
          <button type="button" onClick={() => navigate("/dashboard")}>
            <ArrowLeft size={17} /> Dashboard
          </button>
        </header>

        {error && (
          <div className="nurse-review-alert error" role="alert">
            <AlertCircle size={18} /><span>{error}</span>
          </div>
        )}
        {message && (
          <div className="nurse-review-alert success" role="status">
            <CheckCircle2 size={18} /><span>{message}</span>
          </div>
        )}

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">02</span>
            <div>
              <h2>Patient and visit</h2>
              <p>All observations and predictions are linked to this patient, visit and assessment session.</p>
            </div>
          </div>

          <div className="nurse-review-select-grid">
            <label>
              Patient
              <select value={patientId} onChange={(event) => resetSession(event.target.value, "")} disabled={loading}>
                <option value="">Select patient</option>
                {patients.map((patient) => (
                  <option key={patient.id} value={patient.id}>
                    {patient.patient_code || "No code"} — {getPatientName(patient)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Visit
              <select value={visitId} onChange={(event) => resetSession(patientId, event.target.value)} disabled={!patientId || loading}>
                <option value="">Select visit</option>
                {patientVisits.map((visit) => (
                  <option key={visit.id} value={visit.id}>
                    {visit.chief_complaint || "Visit"} — {formatDate(visit.created_at)}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {loading && <p className="nurse-review-muted">Loading patients and visits...</p>}
          {selectedPatient && visitId && (
            <div className="nurse-review-session">
              <span>Patient status</span><strong>{displayStatus(selectedPatient.status)}</strong>
              <span>Visit status</span><strong>{displayStatus(selectedVisit?.status)}</strong>
              <span>Patient</span><strong>{getPatientName(selectedPatient)}</strong>
              <span>Patient ID</span><code>{patientId}</code>
              <span>Visit ID</span><code>{visitId}</code>
              <span>Assessment session ID</span><code>{assessmentId}</code>
              {sessionRegistered && <><span>Session status</span><strong>{sessionMetadata?.session_status || "OPEN"}</strong><span>Created by</span><code>{sessionMetadata?.created_by || "Current staff user"}</code></>}
            </div>
          )}
          {!loading && patientId && patientVisits.length === 0 && (
            <p className="nurse-review-inline-warning">This patient has no visit in the returned visit list. Verify the selected visit before continuing.</p>
          )}
        </section>



        {sessionResolved && selectedPatient && visitId && (
          <NurseMlPredictionPanel
              key={`${patientId}-${visitId}-${assessmentId}`}
              patient={selectedPatient}
              visit={selectedVisit}
              patientId={patientId}
              visitId={visitId}
              assessmentId={assessmentId}
              assessmentSessionReady={sessionRegistered}
              observationRevision={savedObservationCount}
              observationsSaved={observationsSaved}
              structuredObservationsSection={structuredObservationsSection}
            />
        )}
      </div>
    </DashboardLayout>
  );
}
