import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowLeft, BrainCircuit, CheckCircle2, ClipboardCheck, Plus, RefreshCw, Save, Search, ShieldAlert, Stethoscope, Trash2, UserCheck } from "lucide-react";
import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./NurseClinicalReview.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patients", icon: Activity, path: "/registered-patients" },
  { name: "Symptom Assessment", icon: Activity, path: "/symptom-assessment" },
  { name: "Vital Signs", icon: Activity, path: "/vital-signs" },
  { name: "Clinical Review", icon: ShieldAlert, path: "/nurse/clinical-review" },
];

const createId = () => globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`;

export default function NurseClinicalReview() {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);
  const [patientId, setPatientId] = useState("");
  const [visitId, setVisitId] = useState("");
  const [assessmentId, setAssessmentId] = useState(createId);
  const [routes, setRoutes] = useState([]);
  const [presentationKey, setPresentationKey] = useState("");
  const [doctorResults, setDoctorResults] = useState(null);
  const [selectedDoctor, setSelectedDoctor] = useState("");
  const [observations, setObservations] = useState([]);
  const [draft, setDraft] = useState({ code: "", name: "", value_type: "BOOLEAN", status: "NOT_ASSESSED", value: "", unit: "", notes: "" });
  const [savedObservationCount, setSavedObservationCount] = useState(0);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    if (!token) { navigate("/login", { replace: true }); return; }
    setLoading(true); setError("");
    try {
      const [p, v, r] = await Promise.all([
        apiRequest("/api/nurse/patients", { accessToken: token }),
        apiRequest("/api/nurse/visits", { accessToken: token }),
        apiRequest("/api/nurse/clinical-routes", { accessToken: token }),
      ]);
      setPatients(p.patients || []);
      setVisits(v.visits || []);
      setRoutes(r.routes || []);
    } catch (err) { setError(err.message || "Unable to load patients, visits or approved speciality routes."); }
    finally { setLoading(false); }
  }, [token, navigate]);

  useEffect(() => { load(); }, [load]);

  const patientVisits = visits.filter(v => String(v.patient_id) === patientId);
  const chosenPatient = patients.find(p => String(p.id) === patientId);

  const changeVisit = (value) => {
    setVisitId(value); setAssessmentId(createId()); setObservations([]); setSavedObservationCount(0); setResult(null); setDoctorResults(null); setSelectedDoctor(""); setMessage("");
  };

  const addObservation = () => {
    const code = draft.code.trim().toLowerCase();
    if (!code) { setError("Observation code is required."); return; }
    if (observations.some(item => item.observation_code === code)) { setError("This observation code is already in the current draft. Use the existing row to edit it or start a new assessment session."); return; }
    const item = {
      observation_code: code,
      observation_name: draft.name.trim() || code,
      value_type: draft.value_type,
      status: draft.status,
      unit: draft.unit.trim() || null,
      notes: draft.notes.trim() || null,
    };
    if (["YES", "NO"].includes(draft.status) && draft.value_type === "BOOLEAN") item.boolean_value = draft.status === "YES";
    if (draft.status === "YES" && draft.value_type === "NUMERIC") {
      const n = Number(draft.value);
      if (draft.value === "" || !Number.isFinite(n)) { setError("Enter a finite numeric value for a YES numeric observation."); return; }
      item.numeric_value = n;
    }
    if (draft.status === "YES" && draft.value_type === "TEXT") {
      if (!draft.value.trim()) { setError("Enter a text value for a YES text observation."); return; }
      item.text_value = draft.value.trim();
    }
    setObservations(items => [...items, item]);
    setResult(null); setDoctorResults(null); setSelectedDoctor("");
    setDraft({ code: "", name: "", value_type: "BOOLEAN", status: "NOT_ASSESSED", value: "", unit: "", notes: "" });
    setError("");
  };

  const saveAndEvaluate = async () => {
    if (!patientId || !visitId) { setError("Select a patient and visit first."); return; }
    if (!observations.length) { setError("Add structured observations before saving this assessment session."); return; }
    setBusy(true); setError(""); setMessage(""); setResult(null);
    try {
      if (observations.length > savedObservationCount) {
        const unsaved = observations.slice(savedObservationCount);
        await apiRequest(`/api/nurse/visits/${visitId}/observations`, {
          method: "POST", accessToken: token, body: { assessment_id: assessmentId, observations: unsaved },
        });
        setSavedObservationCount(observations.length);
      }
      const evaluation = await apiRequest("/api/triage/evaluate-from-records", {
        method: "POST", accessToken: token,
        body: { patient_id: patientId, visit_id: visitId, assessment_id: assessmentId },
      });
      setResult(evaluation.triage_result || null);
      setMessage("Assessment records were evaluated in draft/shadow mode.");
    } catch (err) { setError(err.message || "Unable to save or evaluate this assessment."); }
    finally { setBusy(false); }
  };

  const findDoctors = async () => {
    if (!result) { setError("Run the assessment review before requesting doctor recommendations."); return; }
    if (!presentationKey) { setError("Select an approved clinical presentation mapping first."); return; }
    setBusy(true); setError(""); setDoctorResults(null); setSelectedDoctor("");
    try {
      const data = await apiRequest("/api/nurse/doctor-recommendations", {
        method: "POST", accessToken: token, body: { presentation_key: presentationKey },
      });
      setDoctorResults(data);
    } catch (err) { setError(err.message || "Unable to find matching doctors."); }
    finally { setBusy(false); }
  };

  const requestAssignment = async () => {
    if (!selectedDoctor || !patientId || !visitId) { setError("Select a currently available doctor and a patient visit."); return; }
    setBusy(true); setError(""); setMessage("");
    try {
      const data = await apiRequest("/api/nurse/doctor-assignments", {
        method: "POST", accessToken: token,
        body: { patient_id: patientId, visit_id: visitId, assessment_id: assessmentId, doctor_user_id: selectedDoctor, presentation_key: presentationKey },
      });
      setMessage(data.message || "Doctor assignment request created.");
    } catch (err) { setError(err.message || "Unable to create doctor assignment request."); }
    finally { setBusy(false); }
  };

  const review = result?.clinical_rule_review;
  const matches = review?.candidate_matches || [];

  return <DashboardLayout role="Nurse" menuItems={MENU}>
    <div className="nurse-review-page">
      <header className="nurse-review-hero"><div><span>CLINICAL WORKFLOW / ASSESSMENT REVIEW</span><h1>Clinical Observation & Triage Review</h1><p>Save assessment-scoped observations and request the existing triage evaluator to return draft review information.</p></div><button type="button" onClick={() => navigate("/dashboard")}><ArrowLeft size={16}/>Dashboard</button></header>
      {error && <div className="nurse-review-error" role="alert"><AlertCircle size={17}/>{error}</div>}
      {message && <div className="nurse-review-success" role="status"><CheckCircle2 size={17}/>{message}</div>}

      <section className="nurse-review-panel">
        <div className="nurse-review-title"><span>1</span><div><h2>Patient and assessment session</h2><p>Select the exact patient and visit. The assessment ID is reused for every observation saved in this session.</p></div></div>
        <div className="nurse-review-selects">
          <label>Patient<select value={patientId} onChange={e => { setPatientId(e.target.value); setVisitId(""); setObservations([]); setSavedObservationCount(0); setResult(null); setAssessmentId(createId()); }}><option value="">Select patient</option>{patients.map(p => <option key={p.id} value={p.id}>{p.patient_code} — {p.first_name} {p.last_name}</option>)}</select></label>
          <label>Visit<select value={visitId} onChange={e => changeVisit(e.target.value)} disabled={!patientId}><option value="">Select visit</option>{patientVisits.map(v => <option key={v.id} value={v.id}>{v.chief_complaint || "Visit"} — {v.created_at ? new Date(v.created_at).toLocaleString() : v.id}</option>)}</select></label>
        </div>
        <div className="nurse-review-session"><span>Assessment session ID</span><code>{assessmentId}</code><small>{chosenPatient?.patient_code || "No patient selected"}</small></div>
        {loading && <p>Loading patient and route catalogue...</p>}
      </section>

      <section className="nurse-review-panel">
        <div className="nurse-review-title"><span>2</span><div><h2>Structured clinical observations</h2><p>Enter canonical observation codes used by the approved Adult IITT observation catalogue. Do not invent codes or convert unassessed findings into negative findings.</p></div></div>
        <div className="nurse-observation-form">
          <label>Canonical observation code<input value={draft.code} onChange={e => setDraft(d => ({ ...d, code: e.target.value }))} placeholder="e.g. code from the approved observation catalogue"/></label>
          <label>Display name<input value={draft.name} onChange={e => setDraft(d => ({ ...d, name: e.target.value }))} placeholder="Optional display label"/></label>
          <label>Value type<select value={draft.value_type} onChange={e => setDraft(d => ({ ...d, value_type: e.target.value }))}><option>BOOLEAN</option><option>NUMERIC</option><option>TEXT</option></select></label>
          <label>Observation status<select value={draft.status} onChange={e => setDraft(d => ({ ...d, status: e.target.value }))}><option>NOT_ASSESSED</option><option>UNKNOWN</option><option>YES</option><option>NO</option></select></label>
          {draft.status === "YES" && <label>Recorded value<input value={draft.value} onChange={e => setDraft(d => ({ ...d, value: e.target.value }))} placeholder={draft.value_type === "BOOLEAN" ? "Boolean is derived from YES" : "Enter recorded value"} disabled={draft.value_type === "BOOLEAN"}/></label>}
          <label>Unit (optional)<input value={draft.unit} onChange={e => setDraft(d => ({ ...d, unit: e.target.value }))} placeholder="Unit, if applicable"/></label>
          <label className="nurse-observation-wide">Notes<input value={draft.notes} onChange={e => setDraft(d => ({ ...d, notes: e.target.value }))} placeholder="Factual observation notes"/></label>
          <button type="button" onClick={addObservation}><Plus size={16}/>Add observation</button>
        </div>
        <div className="nurse-observation-list">{observations.map((item, index) => <article key={`${item.observation_code}-${index}`}><div><strong>{item.observation_name}</strong><small>{item.observation_code} · {item.value_type} · {item.status}</small></div><button type="button" disabled={index < savedObservationCount} onClick={() => { if (index >= savedObservationCount) setObservations(rows => rows.filter((_, i) => i !== index)); }} aria-label="Remove observation"><Trash2 size={16}/></button></article>)}</div>
        <button className="nurse-evaluate-button" type="button" onClick={saveAndEvaluate} disabled={busy || !visitId || observations.length === 0}><BrainCircuit size={17}/>{busy ? "Processing..." : savedObservationCount > 0 ? "Save new observations and evaluate" : "Save observations and evaluate"}</button>
      </section>

      {result && <section className="nurse-review-panel nurse-result-panel">
        <div className="nurse-review-title"><span>3</span><div><h2>Draft triage evaluator response</h2><p>These findings are for clinical review only.</p></div></div>
        <div className="nurse-result-status"><span>Evaluation status</span><strong>{result.evaluation_status || "Not available"}</strong><b>Classification enabled: {String(review?.classification_enabled ?? false)}</b><small>Urgency level: {result.urgency_level || "Not assigned"}</small></div>
        <div className="nurse-result-columns">
          <article><h3>Candidate matches</h3>{matches.length ? matches.map((m, i) => <div className="nurse-candidate" key={`${m.rule_id || "match"}-${i}`}><strong>{m.description || m.rule_id}</strong><small>{m.rule_id || "Rule ID unavailable"}</small><p>{(m.evidence || []).join(", ")}</p></div>) : <p>No candidate matches returned.</p>}</article>
          <article><h3>High-risk vital review</h3>{(review?.high_risk_vital_signs || []).length ? (review.high_risk_vital_signs).map((v, i) => <p key={i}>{typeof v === "string" ? v : JSON.stringify(v)}</p>) : <p>No high-risk vital-sign candidates returned.</p>}</article>
          <article><h3>Missing information</h3>{(result.missing_information || []).length ? result.missing_information.map((v, i) => <p key={i}>{v}</p>) : <p>No missing information reported by this evaluation response.</p>}</article>
        </div>
        <div className="nurse-review-warning"><ShieldAlert size={18}/><p>Draft/shadow output only. The backend has not assigned RED/YELLOW/GREEN, Emergency/Urgent/Routine, or a disease diagnosis. Follow local emergency escalation and obtain clinician review.</p></div>
      </section>}

      <section className="nurse-review-panel">
        <div className="nurse-review-title"><span>4</span><div><h2>Doctor speciality matching</h2><p>Only active, clinically approved presentation-to-speciality mappings can be used for recommendations.</p></div></div>
        <div className="nurse-routing-form"><label>Approved presentation<select value={presentationKey} onChange={e => { setPresentationKey(e.target.value); setDoctorResults(null); setSelectedDoctor(""); }}><option value="">Select approved mapping</option>{routes.map(route => <option key={route.presentation_key} value={route.presentation_key}>{route.presentation_key} — {route.speciality} / {route.department}</option>)}</select></label><button type="button" onClick={findDoctors} disabled={busy || !presentationKey}><Search size={16}/>Find doctors</button></div>
        {routes.length === 0 && <p className="nurse-review-muted">No approved speciality mappings are active yet. This is expected until a clinical supervisor approves the mapping catalogue.</p>}
        {doctorResults && <div className="nurse-routing-results"><div className="nurse-routing-status">{doctorResults.recommendation_status}: {doctorResults.mapping?.speciality || doctorResults.message}</div>
          {(doctorResults.available_doctors || []).length > 0 ? <><label className="nurse-doctor-pick">Available matching doctor<select value={selectedDoctor} onChange={e => setSelectedDoctor(e.target.value)}><option value="">Choose doctor</option>{doctorResults.available_doctors.map(doc => <option key={doc.user_id} value={doc.user_id}>{doc.full_name} — {doc.staff_code}</option>)}</select></label><button type="button" onClick={requestAssignment} disabled={busy || !selectedDoctor}><UserCheck size={16}/>Request assignment</button></> : <p>No doctor is currently both marked AVAILABLE and within an active recorded shift. Review the alternative statuses and follow the facility escalation process.</p>}
          {(doctorResults.other_doctors || []).map(doc => <small key={doc.user_id}>{doc.full_name}: {doc.availability_status} {doc.routing_note ? `— ${doc.routing_note}` : ""} {doc.expected_available_at ? `— expected ${new Date(doc.expected_available_at).toLocaleString()}` : ""}</small>)}
        </div>}
      </section>
    </div>
  </DashboardLayout>;
}
