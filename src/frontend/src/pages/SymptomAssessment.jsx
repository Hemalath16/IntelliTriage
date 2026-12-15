import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  BrainCircuit,
  CalendarDays,
  CheckCircle2,
  FileText,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserRound,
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

function asDisplayText(value) {
  if (value === null || value === undefined || value === "") return "Not recorded";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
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
  const [assessmentId, setAssessmentId] = useState(location.state?.assessment_id || createAssessmentId());

  const [observations, setObservations] = useState([]);
  const [savedObservationCount, setSavedObservationCount] = useState(0);
  const [draft, setDraft] = useState({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });

  const [triageResult, setTriageResult] = useState(null);
  const [evaluationCompleted, setEvaluationCompleted] = useState(false);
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

  const patientVisits = useMemo(
    () => visits.filter((visit) => String(visit.patient_id) === String(patientId)),
    [visits, patientId]
  );
  const selectedPatient = patients.find((patient) => String(patient.id) === String(patientId)) || initialPatient;
  const selectedVisit = patientVisits.find((visit) => String(visit.id) === String(visitId)) || location.state?.visit || null;
  const selectedDefinition = OBSERVATION_CATALOG.find((item) => item.value === draft.code);

  const resetSession = (nextPatientId, nextVisitId) => {
    setPatientId(nextPatientId);
    setVisitId(nextVisitId);
    setAssessmentId(createAssessmentId());
    setObservations([]);
    setSavedObservationCount(0);
    setTriageResult(null);
    setEvaluationCompleted(false);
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
    setDraft({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });
    setTriageResult(null);
    setEvaluationCompleted(false);
    setError("");
    setMessage("");
  };

  const saveAndEvaluate = async () => {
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
    setTriageResult(null);
    setEvaluationCompleted(false);

    try {
      if (observations.length > savedObservationCount) {
        const unsaved = observations.slice(savedObservationCount);
        await apiRequest(`/api/nurse/visits/${encodeURIComponent(visitId)}/observations`, {
          method: "POST",
          accessToken: token,
          body: { assessment_id: assessmentId, observations: unsaved },
        });
        setSavedObservationCount(observations.length);
      }

      const evaluation = await apiRequest("/api/triage/evaluate-from-records", {
        method: "POST",
        accessToken: token,
        body: { patient_id: patientId, visit_id: visitId, assessment_id: assessmentId },
      });

      const result = evaluation?.triage_result || null;
      if (!result || typeof result !== "object") {
        throw new Error("The clinical evaluator returned no structured result. Check the backend response before continuing.");
      }

      setTriageResult(result);
      setEvaluationCompleted(true);
      setMessage("Clinical observations saved and the draft clinical evaluator completed. Generate the disease prediction in the next section.");
    } catch (err) {
      console.error("CLINICAL EVALUATION ERROR:", err);
      setError(err?.message || "Unable to save observations or run the clinical evaluator.");
    } finally {
      setBusy(false);
    }
  };

  const candidateMatches = triageResult?.clinical_rule_review?.candidate_matches || [];
  const unresolvedCriteria = triageResult?.clinical_rule_review?.unresolved_criteria || [];
  const evaluatorIsDraftOnly =
    triageResult?.clinical_rule_review?.mode === "draft_shadow_only" ||
    triageResult?.clinical_rule_review?.classification_enabled === false;

  return (
    <DashboardLayout role="Nurse" staffName="Nurse" menuItems={MENU}>
      <div className="nurse-review-page">
        <header className="nurse-review-hero">
          <div>
            <span>INTELLITRIAGE / NURSE WORKSPACE</span>
            <h1>Clinical Assessment & Disease Prediction</h1>
            <p>Save structured clinical observations, review the draft clinical evaluator output, then generate the symptom-based ML prediction and doctor recommendations.</p>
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
            <span className="nurse-step">01</span>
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
              <span>Patient</span><strong>{getPatientName(selectedPatient)}</strong>
              <span>Patient ID</span><code>{patientId}</code>
              <span>Visit ID</span><code>{visitId}</code>
              <span>Assessment session ID</span><code>{assessmentId}</code>
            </div>
          )}
          {!loading && patientId && patientVisits.length === 0 && (
            <p className="nurse-review-inline-warning">This patient has no visit in the returned visit list. Verify the selected visit before continuing.</p>
          )}
        </section>

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">02</span>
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
                      setEvaluationCompleted(false);
                      setTriageResult(null);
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
            <button type="button" className="nurse-evaluate-button" onClick={saveAndEvaluate} disabled={busy || loading || !patientId || !visitId || observations.length === 0}>
              {busy ? <RefreshCw size={17} /> : <BrainCircuit size={17} />}
              {busy ? "Saving and evaluating..." : "Save observations and run clinical evaluator"}
            </button>
          </div>
        </section>

        {evaluationCompleted && triageResult && (
          <section className="nurse-review-panel">
            <div className="nurse-review-panel-heading">
              <span className="nurse-step">03</span>
              <div>
                <h2>Clinical evaluator findings — draft review</h2>
                <p>{triageResult.explanation?.summary || "The evaluator response is available for review."}</p>
              </div>
            </div>

            <div className="nurse-review-safety">
              <ShieldAlert size={19} />
              <p>
                Evaluation status: <strong>{triageResult.evaluation_status || "Returned"}</strong>.
                {evaluatorIsDraftOnly
                  ? " This response is explicitly marked draft/shadow only; clinical classification is disabled."
                  : " This evaluator response requires qualified clinical review and must not be treated as an independently confirmed diagnosis."}
                {triageResult.urgency_level
                  ? ` Evaluator urgency field: ${triageResult.urgency_level}.`
                  : " No urgency level was returned."}
              </p>
            </div>

            {Array.isArray(triageResult.possible_conditions) && triageResult.possible_conditions.length > 0 && (
              <div className="nurse-observation-list">
                <strong>Evaluator possible conditions</strong>
                {triageResult.possible_conditions.map((item, index) => (
                  <article key={`condition-${index}`}>
                    <div><strong>{typeof item === "string" ? item : asDisplayText(item)}</strong></div>
                  </article>
                ))}
              </div>
            )}

            {Array.isArray(triageResult.red_flags) && triageResult.red_flags.length > 0 && (
              <div className="nurse-review-inline-warning">
                Evaluator red-flag output: {triageResult.red_flags.map((item) => typeof item === "string" ? item : asDisplayText(item)).join("; ")}
              </div>
            )}

            {Array.isArray(triageResult.missing_information) && triageResult.missing_information.length > 0 && (
              <div className="nurse-review-inline-warning">
                Missing information: {triageResult.missing_information.map((item) => typeof item === "string" ? item : asDisplayText(item)).join("; ")}
              </div>
            )}

            {triageResult.explanation?.clinical_rule_explanation && (
              <p className="nurse-review-description">{triageResult.explanation.clinical_rule_explanation}</p>
            )}

            {candidateMatches.length > 0 && (
              <div className="nurse-observation-list">
                <strong>Draft clinical rule candidate matches ({candidateMatches.length})</strong>
                {candidateMatches.map((item, index) => (
                  <article key={`${item.rule_id || item.observation_name || "candidate"}-${index}`}>
                    <div>
                      <strong>{item.observation_name || item.rule_id || `Candidate ${index + 1}`}</strong>
                      <small>{item.criterion_group || item.status || "Draft candidate"}</small>
                    </div>
                  </article>
                ))}
              </div>
            )}

            {unresolvedCriteria.length > 0 && (
              <div className="nurse-review-inline-warning">
                Unresolved criteria: {unresolvedCriteria.map((item) => typeof item === "string" ? item : asDisplayText(item)).join("; ")}
              </div>
            )}

            <details className="nurse-review-evaluator-details">
              <summary>View complete draft evaluator response</summary>
              <pre className="nurse-review-data">{asDisplayText(triageResult)}</pre>
            </details>
          </section>
        )}

        {evaluationCompleted && selectedPatient && visitId && (
          <section className="nurse-review-panel">
            <div className="nurse-review-panel-heading">
              <span className="nurse-step">04</span>
              <div>
                <h2>ML disease prediction and doctor mapping</h2>
                <p>The current research-only model uses the saved symptom names. The approved speciality registry determines doctor recommendations.</p>
              </div>
            </div>
            <div className="nurse-review-safety">
              <ShieldCheck size={19} />
              <p>Clinical evaluator findings and ML disease candidates are separate outputs. Model scores are ranking scores, not calibrated probabilities or confirmed diagnoses. A clinician must review all results.</p>
            </div>
            <NurseMlPredictionPanel
              key={`${patientId}-${visitId}-${assessmentId}`}
              patient={selectedPatient}
              visit={selectedVisit}
              patientId={patientId}
              visitId={visitId}
              assessmentId={assessmentId}
            />
          </section>
        )}
      </div>
    </DashboardLayout>
  );
}
