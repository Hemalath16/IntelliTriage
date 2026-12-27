import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { Activity, AlertCircle, ArrowLeft, CheckCircle2, RotateCcw, Save, ArrowRight } from "lucide-react";
import { apiRequest } from "../services/api";
import BrandLogo from "../components/BrandLogo";
import { createAssessmentSessionId, ensureAssessmentSession } from "../services/assessmentSession";
import PatientVisitPicker from "../components/PatientVisitPicker";
import { useDashboardNavigate, useDashboardWorkflowState } from "./dashboards/DashboardSectionContext";
import "./VitalSigns.css";
import "./NurseFormsTypography.css";

const FIELDS = [
  ["temperature", "Temperature", "°C", "any"],
  ["heart_rate", "Heart Rate", "bpm", "1"],
  ["respiratory_rate", "Respiratory Rate", "breaths/min", "1"],
  ["systolic_bp", "Systolic Blood Pressure", "mmHg", "1"],
  ["diastolic_bp", "Diastolic Blood Pressure", "mmHg", "1"],
  ["oxygen_saturation", "Oxygen Saturation", "%", "any"],
];
const emptyForm = { temperature: "", heart_rate: "", respiratory_rate: "", systolic_bp: "", diastolic_bp: "", oxygen_saturation: "", avpu: "" };

export default function VitalSigns() {
  const navigate = useDashboardNavigate();
  const location = useLocation();
  const workflowState = useDashboardWorkflowState() || location.state || {};
  const patient = workflowState.patient || null;
  const visit = workflowState.visit || null;
  const visitId = workflowState.visit_id || visit?.id || "";
  const patientId = patient?.id || "";
  const [assessmentSessionId, setAssessmentSessionId] = useState(() => workflowState.assessment_session_id || createAssessmentSessionId());
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [form, setForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(null);
  const [sessionReady, setSessionReady] = useState(false);
  const [sessionLoading, setSessionLoading] = useState(false);
  const [sessionError, setSessionError] = useState("");
  const sessionOpeningRef = useRef(false);

  const openAssessmentSession = useCallback(async () => {
    if (!token || !patientId || !visitId || sessionOpeningRef.current || sessionReady) return;
    sessionOpeningRef.current = true;
    setSessionLoading(true);
    setSessionError("");
    try {
      const response = await ensureAssessmentSession(apiRequest, token, patientId, visitId, assessmentSessionId);
      const returnedSessionId = response?.assessment_session?.id || response?.assessment_session_id;
      if (returnedSessionId) setAssessmentSessionId(returnedSessionId);
      setSessionReady(true);
    } catch (err) {
      setSessionError(err.message || "Unable to open the assessment session.");
    } finally {
      sessionOpeningRef.current = false;
      setSessionLoading(false);
    }
  }, [assessmentSessionId, patientId, sessionReady, token, visitId]);

  useEffect(() => {
    if (!token || !patientId || !visitId) return undefined;
    const timerId = window.setTimeout(() => { void openAssessmentSession(); }, 0);
    return () => window.clearTimeout(timerId);
  }, [openAssessmentSession, patientId, token, visitId]);

  const update = (event) => { const { name, value } = event.target; setForm((old) => ({ ...old, [name]: value })); setError(""); setSaved(null); };

  const submit = async (event) => {
    event.preventDefault();
    if (!token) { navigate("/login", { replace: true }); return; }
    if (!patient?.id || !visitId) { setError("Select a patient and create or continue a visit before recording vital signs."); return; }
    if (!sessionReady) { setError("The assessment session is still being verified. Try again shortly."); return; }
    const hasValue = FIELDS.some(([key]) => form[key] !== "") || Boolean(form.avpu);
    if (!hasValue) { setError("Enter at least one measurement or AVPU finding."); return; }
    const body = {};
    for (const [key] of FIELDS) {
      if (form[key] !== "") {
        const value = Number(form[key]);
        if (!Number.isFinite(value)) { setError(`Enter a valid number for ${key}.`); return; }
        if (["heart_rate", "respiratory_rate", "systolic_bp", "diastolic_bp"].includes(key) && (!Number.isInteger(value) || value <= 0)) { setError(`${key} must be a positive whole number.`); return; }
        body[key] = value;
      }
    }
    if (form.avpu) body.avpu = form.avpu;
    body.assessment_session_id = assessmentSessionId;
    setBusy(true); setError("");
    try {
      const result = await apiRequest(`/api/nurse/visits/${encodeURIComponent(visitId)}/vitals`, { method: "POST", accessToken: token, body });
      setSaved(result.vital_signs?.[0] || result.vital_signs || result);
    } catch (err) { setError(err.message || "Unable to save vital signs."); }
    finally { setBusy(false); }
  };

  return <div className="vitals-page"><div className="vitals-container">
    <header className="vitals-header"><BrandLogo className="workflow-header-brand" compactOnMobile /><button type="button" className="vitals-back-button" onClick={() => navigate("/patient-symptoms", { state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId } })}><ArrowLeft size={18}/>Back to Symptoms</button><div className="vitals-heading"><div className="vitals-heading-icon"><Activity size={27}/></div><div><h1>Vital Signs</h1><p>Workflow step 3 · Record measurements against the same patient visit and assessment session.</p></div></div></header>
    <main className="vitals-content">
      {error && <div className="vitals-error" role="alert"><AlertCircle size={17}/>{error}</div>}{sessionError && <div className="vitals-error" role="alert"><AlertCircle size={17}/>{sessionError}</div>}
      {saved && <div className="vitals-info-card" role="status"><CheckCircle2 size={19}/><div><strong>Vital signs saved successfully</strong><p>Continue to review the patient's documented medical history. If no history is present, you can skip that section.</p></div></div>}
      {!patient?.id || !visitId ? <PatientVisitPicker title="Choose a patient before recording vital signs" onContinue={(selectedPatient) => navigate("/create-visit", { state: { patient: selectedPatient } })}/> : <>
      <form className="vitals-form" onSubmit={submit} noValidate>
        <div className="vitals-section-heading"><h2>Selected Patient</h2><p>Vital signs will be saved to the active visit and assessment session.</p></div>
        <div className="vitals-patient-summary"><div><small>PATIENT</small><strong>{`${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient"}</strong></div><span>{patient.patient_code || "Patient code unavailable"}</span></div>
        <div className="vitals-divider"/><div className="vitals-section-heading"><h2>Vital Sign Measurements</h2><p>Only enter available, measured values.</p></div>
        <div className="vitals-grid">{FIELDS.map(([key, label, unit, step]) => <div className="vitals-field" key={key}><label htmlFor={key}>{label} ({unit})</label><input id={key} name={key} type="number" step={step} value={form[key]} onChange={update} placeholder={`Enter ${label.toLowerCase()}`}/></div>)}</div>
        <div className="vitals-divider"/><div className="vitals-section-heading"><h2>Consciousness Assessment (AVPU)</h2><p>Record observed response according to your facility protocol.</p></div>
        <div className="vitals-field"><label htmlFor="avpu">AVPU Status</label><select id="avpu" name="avpu" value={form.avpu} onChange={update}><option value="">Not recorded</option><option value="A">A — Alert</option><option value="V">V — Responds to Voice</option><option value="P">P — Responds to Pain</option><option value="U">U — Unresponsive</option></select></div>
        <div className="vitals-actions"><button type="button" className="vitals-reset" onClick={() => { setForm(emptyForm); setSaved(null); setError(""); }} disabled={busy}><RotateCcw size={16}/>Clear Form</button>{sessionReady ? <button type="submit" className="vitals-submit" disabled={busy}><Save size={17}/>{busy ? "Saving..." : "Save Vital Signs"}</button> : <button type="button" className="vitals-submit" onClick={openAssessmentSession} disabled={sessionLoading}><Activity size={17}/>{sessionLoading ? "Opening assessment session..." : "Open assessment session"}</button>}</div>
      </form>
      </>}
      {saved && <section className="vitals-review"><h2>Next workflow step</h2><p>Review any documented medical history. The next page can be skipped when no history is recorded.</p><button type="button" className="vitals-submit" onClick={() => navigate("/visit-medical-history", { state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId } })}><ArrowRight size={17}/>Continue to Medical History Review</button></section>}
    </main>
  </div></div>;
}
