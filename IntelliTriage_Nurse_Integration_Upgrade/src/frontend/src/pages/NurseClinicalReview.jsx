import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Activity, AlertCircle, ArrowLeft, ArrowRight, BrainCircuit, CalendarClock,
  CheckCircle2, ClipboardCheck, Plus, RefreshCw, Save, ShieldAlert,
  ShieldCheck, Stethoscope, Trash2, UserRound, Users
} from "lucide-react";
import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./NurseClinicalReview.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patients", icon: Users, path: "/registered-patients" },
  { name: "Symptom Assessment", icon: Activity, path: "/symptom-assessment" },
  { name: "Vital Signs", icon: Activity, path: "/vital-signs" },
  { name: "Clinical Review", icon: ShieldAlert, path: "/nurse/clinical-review" },
];

// Keys are copied from the existing Adult IITT candidate evaluator.
// Do not add free-form or unreviewed observation codes here.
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
  { value: "capillary_refill_time", label: "Capillary refill time (numeric seconds)", group: "RED criteria", value_type: "NUMERIC", unit: "seconds" },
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
  { value: "urgent_surgical_diagnosis", label: "Known diagnosis requiring urgent surgery", group: "YELLOW criteria" },
  { value: "sexual_assault", label: "Sexual assault", group: "YELLOW criteria" },
  { value: "acute_testicular_scrotal_pain_or_priapism", label: "Acute testicular / scrotal pain or priapism", group: "YELLOW criteria" },
  { value: "unable_to_pass_urine", label: "Unable to pass urine", group: "YELLOW criteria" },
  { value: "time_sensitive_prophylaxis_exposure", label: "Exposure requiring time-sensitive prophylaxis", group: "YELLOW criteria" },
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
  { value: "YES", label: "Yes", tone: "yes" },
  { value: "NO", label: "No", tone: "no" },
  { value: "UNKNOWN", label: "Unknown", tone: "unknown" },
  { value: "NOT_ASSESSED", label: "Not assessed", tone: "not-assessed" },
];

function createAssessmentId() {
  if (globalThis.crypto?.randomUUID) {
    return globalThis.crypto.randomUUID();
  }
  const bytes = Array.from({ length: 16 }, () => Math.floor(Math.random() * 256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = bytes.map((value) => value.toString(16).padStart(2, "0"));
  return [
    hex.slice(0, 4).join(""),
    hex.slice(4, 6).join(""),
    hex.slice(6, 8).join(""),
    hex.slice(8, 10).join(""),
    hex.slice(10, 16).join(""),
  ].join("-");
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not recorded";
  return date.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function PatientOption({ patient }) {
  return `${patient.patient_code || "No code"} — ${patient.first_name || ""} ${patient.last_name || ""}`.trim();
}

export default function NurseClinicalReview() {
  const navigate = useNavigate();
  const location = useLocation();
  const token = sessionStorage.getItem("intellitriage_access_token");
  const initialPatient = location.state?.patient || null;
  const initialVisitId = location.state?.visit_id || location.state?.visit?.id || location.state?.visit?.visit_id || "";

  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);
  const [patientId, setPatientId] = useState(initialPatient?.id || "");
  const [visitId, setVisitId] = useState(initialVisitId);
  const [assessmentId, setAssessmentId] = useState(createAssessmentId);
  const [routes, setRoutes] = useState([]);
  const [presentationKey, setPresentationKey] = useState("");
  const [doctorResults, setDoctorResults] = useState(null);
  const [selectedDoctor, setSelectedDoctor] = useState("");
  const [observations, setObservations] = useState([]);
  const [draft, setDraft] = useState({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });
  const [savedObservationCount, setSavedObservationCount] = useState(0);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  let storedStaff = {};
  try { storedStaff = JSON.parse(sessionStorage.getItem("intellitriage_staff") || "{}"); } catch { storedStaff = {}; }

  const load = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [patientResult, visitResult, routeResult] = await Promise.all([
        apiRequest("/api/nurse/patients", { accessToken: token }),
        apiRequest("/api/nurse/visits", { accessToken: token }),
        apiRequest("/api/nurse/clinical-routes", { accessToken: token }),
      ]);
      setPatients(patientResult.patients || []);
      setVisits(visitResult.visits || []);
      setRoutes(routeResult.routes || []);
    } catch (err) {
      setError(err.message || "Unable to load patients, visits or approved speciality routes.");
      if ([401, 403].includes(err.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally {
      setLoading(false);
    }
  }, [token, navigate]);

  useEffect(() => { void load(); }, [load]);

  const patientVisits = useMemo(
    () => visits.filter((visit) => String(visit.patient_id) === String(patientId)),
    [visits, patientId]
  );
  const chosenPatient = patients.find((patient) => String(patient.id) === String(patientId)) || initialPatient;
  const selectedDefinition = OBSERVATION_CATALOG.find((item) => item.value === draft.code);
  const valueType = selectedDefinition?.value_type || "BOOLEAN";
  const selectedRoute = routes.find((route) => route.presentation_key === presentationKey);

  const resetAssessment = (nextPatientId, nextVisitId) => {
    setPatientId(nextPatientId);
    setVisitId(nextVisitId);
    setAssessmentId(createAssessmentId());
    setObservations([]);
    setSavedObservationCount(0);
    setResult(null);
    setDoctorResults(null);
    setSelectedDoctor("");
    setPresentationKey("");
    setMessage("");
    setError("");
  };

  const addObservation = () => {
    const definition = OBSERVATION_CATALOG.find((item) => item.value === draft.code);
    if (!definition) {
      setError("Choose an observation from the approved Adult IITT observation list.");
      return;
    }
    if (observations.some((item) => item.observation_code === definition.value)) {
      setError("This observation is already present in this assessment session.");
      return;
    }
    const item = {
      observation_code: definition.value,
      observation_name: definition.value,
      value_type: definition.value_type || "BOOLEAN",
      status: draft.status,
      unit: definition.unit || null,
      notes: draft.notes.trim() || null,
    };
    if (item.value_type === "BOOLEAN" && ["YES", "NO"].includes(item.status)) {
      item.boolean_value = item.status === "YES";
    }
    if (item.value_type === "NUMERIC" && item.status === "YES") {
      const numericValue = Number(draft.value);
      if (draft.value === "" || !Number.isFinite(numericValue)) {
        setError("Enter a valid finite numeric value for this observation.");
        return;
      }
      item.numeric_value = numericValue;
    }
    setObservations((items) => [...items, item]);
    setDraft({ code: "", status: "NOT_ASSESSED", value: "", notes: "" });
    setResult(null);
    setDoctorResults(null);
    setSelectedDoctor("");
    setError("");
  };

  const saveAndEvaluate = async () => {
    if (!patientId || !visitId) {
      setError("Select a patient and visit before evaluating this assessment.");
      return;
    }
    if (!observations.length) {
      setError("Add at least one structured observation before evaluation.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    setResult(null);
    try {
      if (observations.length > savedObservationCount) {
        const unsaved = observations.slice(savedObservationCount);
        await apiRequest(`/api/nurse/visits/${visitId}/observations`, {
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
      setResult(evaluation.triage_result || null);
      setMessage("Observations were saved and the existing evaluator returned a draft/shadow review.");
    } catch (err) {
      setError(err.message || "Unable to save observations or evaluate this assessment.");
    } finally {
      setBusy(false);
    }
  };

  const findDoctors = async () => {
    if (!result) {
      setError("Run the assessment review before requesting doctor recommendations.");
      return;
    }
    if (!presentationKey) {
      setError("Choose an active, clinically approved speciality mapping.");
      return;
    }
    setBusy(true);
    setError("");
    setDoctorResults(null);
    setSelectedDoctor("");
    try {
      const data = await apiRequest("/api/nurse/doctor-recommendations", {
        method: "POST",
        accessToken: token,
        body: { presentation_key: presentationKey },
      });
      setDoctorResults(data);
    } catch (err) {
      setError(err.message || "Unable to retrieve doctor recommendations.");
    } finally {
      setBusy(false);
    }
  };

  const requestAssignment = async () => {
    if (!selectedDoctor || !patientId || !visitId || !presentationKey) {
      setError("Select a patient, visit, approved route and currently available doctor.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const data = await apiRequest("/api/nurse/doctor-assignments", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patientId,
          visit_id: visitId,
          assessment_id: assessmentId,
          doctor_user_id: selectedDoctor,
          presentation_key: presentationKey,
        },
      });
      setMessage(data.message || "Doctor assignment request created. Doctor confirmation is still required.");
    } catch (err) {
      setError(err.message || "Unable to create doctor assignment request.");
    } finally {
      setBusy(false);
    }
  };

  const review = result?.clinical_rule_review;
  const candidateMatches = review?.candidate_matches || [];
  const highRiskVitals = review?.high_risk_vital_signs || [];
  const unresolved = review?.unresolved_criteria || [];
  const unassessed = review?.unassessed_observations || [];
  const doctorChoices = doctorResults?.available_doctors || [];
  const otherDoctors = doctorResults?.other_doctors || [];

  return (
    <DashboardLayout role="Nurse" staffName={storedStaff.full_name || "Nurse"} menuItems={MENU}>
      <div className="nurse-review-page">
        <header className="nurse-review-hero">
          <div><span>CLINICAL WORKFLOW / ASSESSMENT REVIEW</span><h1>Clinical Observation & Triage Review</h1><p>Record structured findings for one assessment session, review candidate criteria and request a doctor using an approved speciality route.</p></div>
          <button type="button" onClick={() => navigate("/dashboard")}><ArrowLeft size={17} />Dashboard</button>
        </header>

        {error && <div className="nurse-review-alert error" role="alert"><AlertCircle size={18} /><span>{error}</span></div>}
        {message && <div className="nurse-review-alert success" role="status"><CheckCircle2 size={18} /><span>{message}</span></div>}

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading"><span className="nurse-step">01</span><div><h2>Patient and assessment session</h2><p>Select the exact patient and visit. The assessment ID is reused for all observations in this session.</p></div></div>
          <div className="nurse-review-select-grid">
            <label>Patient<select value={patientId} onChange={(event) => resetAssessment(event.target.value, "")}><option value="">Select patient</option>{patients.map((patient) => <option key={patient.id} value={patient.id}>{PatientOption({ patient })}</option>)}</select></label>
            <label>Visit<select value={visitId} onChange={(event) => resetAssessment(patientId, event.target.value)} disabled={!patientId}><option value="">Select visit</option>{patientVisits.map((visit) => <option key={visit.id} value={visit.id}>{visit.chief_complaint || "Visit"} · {formatDate(visit.created_at)}</option>)}</select></label>
          </div>
          <div className="nurse-review-session"><span>Assessment session ID</span><code>{assessmentId}</code><span className="nurse-session-patient">{chosenPatient?.patient_code || "No patient selected"}</span></div>
          {loading && <p className="nurse-review-muted">Loading patient records, visits and approved speciality routes…</p>}
          {!loading && patientId && patientVisits.length === 0 && <p className="nurse-review-inline-warning">No visit exists for this patient. Create a visit before recording an assessment.</p>}
        </section>

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading"><span className="nurse-step">02</span><div><h2>Structured clinical observations</h2><p>Choose from the observation names supported by the current draft Adult IITT evaluator. Unassessed findings must remain Not assessed or Unknown.</p></div></div>
          <div className="nurse-observation-form">
            <label className="nurse-observation-full">Observation<select value={draft.code} onChange={(event) => setDraft((old) => ({ ...old, code: event.target.value, value: "" }))}><option value="">Select an approved evaluator observation</option>{[...new Set(OBSERVATION_CATALOG.map((item) => item.group))].map((group) => <optgroup label={group} key={group}>{OBSERVATION_CATALOG.filter((item) => item.group === group).map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</optgroup>)}</select></label>
            <div className="nurse-observation-full"><span className="nurse-field-label">Observed status</span><div className="nurse-observation-status-toggles" role="group" aria-label="Observed status">{STATUS_OPTIONS.map((item) => <button type="button" key={item.value} className={`nurse-observation-toggle ${item.tone} ${draft.status === item.value ? "selected" : ""}`} aria-pressed={draft.status === item.value} onClick={() => setDraft((old) => ({ ...old, status: item.value, value: "" }))}>{item.label}</button>)}</div></div>
            {selectedDefinition?.value_type === "NUMERIC" && draft.status === "YES" && <label>Measured value ({selectedDefinition.unit})<input type="number" step="any" value={draft.value} onChange={(event) => setDraft((old) => ({ ...old, value: event.target.value }))} placeholder="Enter measured value" /></label>}
            <label className="nurse-observation-full">Factual note (optional)<input value={draft.notes} maxLength={500} onChange={(event) => setDraft((old) => ({ ...old, notes: event.target.value }))} placeholder="Document what was observed; avoid interpretation." /></label>
            <button type="button" className="nurse-add-observation" onClick={addObservation} disabled={!visitId || busy}><Plus size={17} />Add observation</button>
          </div>
          <div className="nurse-observation-list">
            {observations.length === 0 ? <div className="nurse-observation-empty">No observations added to this assessment yet.</div> : observations.map((item, index) => {
              const definition = OBSERVATION_CATALOG.find((catalogueItem) => catalogueItem.value === item.observation_code);
              return <article key={`${item.observation_code}-${index}`}><div><strong>{definition?.label || item.observation_name}</strong><small>{item.observation_code} · {item.status}{item.numeric_value !== undefined ? ` · ${item.numeric_value} ${item.unit || ""}` : ""}</small></div><button type="button" disabled={index < savedObservationCount || busy} onClick={() => setObservations((rows) => rows.filter((_, rowIndex) => rowIndex !== index))} aria-label="Remove unsaved observation"><Trash2 size={17} /></button></article>;
            })}
          </div>
          <div className="nurse-review-actions"><span>{savedObservationCount} of {observations.length} observations saved in this session</span><button type="button" className="nurse-evaluate-button" onClick={saveAndEvaluate} disabled={busy || !visitId || observations.length === 0}><BrainCircuit size={17} />{busy ? "Processing…" : "Save observations & evaluate"}</button></div>
        </section>

        {result && (
          <section className="nurse-review-panel nurse-result-panel">
            <div className="nurse-review-panel-heading"><span className="nurse-step">03</span><div><h2>Draft triage evaluator response</h2><p>These are candidate findings for clinician review, not a final emergency classification or diagnosis.</p></div></div>
            <div className="nurse-evaluation-banner"><div><span>Evaluation status</span><strong>{result.evaluation_status || "Not available"}</strong></div><div><span>Classification enabled</span><strong>{String(review?.classification_enabled ?? result.classification_enabled ?? false)}</strong></div><div><span>Urgency level</span><strong>Not assigned</strong></div></div>
            <div className="nurse-result-grid">
              <article><h3>Candidate matches ({candidateMatches.length})</h3>{candidateMatches.length ? candidateMatches.map((item, index) => <div className="nurse-result-item" key={`${item.rule_id || item.observation_name}-${index}`}><strong>{item.description || item.observation_name || "Candidate criterion"}</strong><small>{item.rule_id || "Rule ID unavailable"} · {item.source_category || "Review"}</small></div>) : <p>No candidate matches returned.</p>}</article>
              <article><h3>High-risk vital-sign findings ({highRiskVitals.length})</h3>{highRiskVitals.length ? highRiskVitals.map((item, index) => <div className="nurse-result-item" key={`${item.rule_id || item.vital_sign}-${index}`}><strong>{item.vital_sign}: {item.value}</strong><small>{item.threshold || item.recommended_action}</small></div>) : <p>No high-risk vital-sign findings were returned by this draft evaluator.</p>}</article>
              <article><h3>Information needing review</h3><p><strong>Unassessed:</strong> {unassessed.length ? unassessed.join(", ") : "None returned"}</p><p><strong>Unresolved:</strong> {unresolved.length ? unresolved.join(", ") : "None returned"}</p><p><strong>Missing:</strong> {(result.missing_information || []).length ? result.missing_information.join(", ") : "None returned"}</p></article>
            </div>
            <div className="nurse-review-safety"><ShieldAlert size={19} /><p>Do not use these candidate matches as an automated RED / YELLOW / GREEN category. Follow your facility's emergency escalation protocol and obtain clinician review.</p></div>
          </section>
        )}

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading"><span className="nurse-step">04</span><div><h2>Approved speciality routing</h2><p>Choose an existing mapping approved by your clinical supervisor. The system does not infer a disease or invent a speciality route.</p></div></div>
          {routes.length === 0 ? <div className="nurse-review-inline-warning">No active, clinically approved speciality mappings are available. Doctor recommendations remain disabled until the clinical supervisor approves mappings.</div> : <div className="nurse-routing-form"><label>Approved clinical presentation<select value={presentationKey} onChange={(event) => { setPresentationKey(event.target.value); setDoctorResults(null); setSelectedDoctor(""); }}><option value="">Select approved presentation</option>{routes.map((route) => <option key={route.presentation_key} value={route.presentation_key}>{route.presentation_key} — {route.department} / {route.speciality}</option>)}</select></label><button type="button" onClick={findDoctors} disabled={busy || !result || !presentationKey}><Search size={17} />Find matching doctors</button></div>}
          {selectedRoute && <div className="nurse-selected-route"><CheckCircle2 size={17} /><span><strong>{selectedRoute.speciality}</strong> · {selectedRoute.department}</span><small>Source: {selectedRoute.source_reference}</small></div>}
          {doctorResults && <div className="nurse-routing-results"><div className="nurse-routing-heading"><strong>{doctorResults.recommendation_status?.replaceAll("_", " ")}</strong><span>Checked: {formatDate(doctorResults.availability_checked_at)}</span></div>
            {doctorChoices.length > 0 ? <><p className="nurse-review-muted">Doctors with a matching approved speciality, recorded Available status and an active duty schedule:</p><div className="nurse-recommended-doctors">{doctorChoices.map((doctor) => <label className={`nurse-recommended-doctor ${selectedDoctor === doctor.user_id ? "selected" : ""}`} key={doctor.user_id}><input type="radio" name="recommendedDoctor" value={doctor.user_id} checked={selectedDoctor === doctor.user_id} onChange={() => setSelectedDoctor(doctor.user_id)} /><span><strong>{doctor.full_name}</strong><small>{doctor.staff_code} · {doctor.specialization} · {doctor.qualification || "Qualification not recorded"}</small></span><b className="status-available">Available</b></label>)}</div><button type="button" className="nurse-request-assignment" onClick={requestAssignment} disabled={busy || !selectedDoctor}><UserRound size={17} />{busy ? "Submitting…" : "Request doctor assignment"}</button></> : <p className="nurse-review-inline-warning">No currently eligible doctor was returned. Check the other recorded statuses or contact the facility coordinator. Do not delay emergency escalation.</p>}
            {otherDoctors.length > 0 && <details className="nurse-other-doctors"><summary>Other matching doctors ({otherDoctors.length})</summary>{otherDoctors.map((doctor) => <div key={doctor.user_id}><span>{doctor.full_name} · {doctor.specialization}</span><b className={`status-${String(doctor.availability_status || "unknown").toLowerCase()}`}>{String(doctor.availability_status || "unknown").replaceAll("_", " ")}</b><small>{doctor.routing_note || "Not currently eligible"}{doctor.expected_available_at ? ` · Expected: ${formatDate(doctor.expected_available_at)}` : ""}</small></div>)}</details>}
          </div>}
        </section>
      </div>
    </DashboardLayout>
  );
}
