import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowLeft, CheckCircle2, RotateCcw, Save, ArrowRight } from "lucide-react";
import { apiRequest } from "../services/api";
import { createAssessmentSessionId, ensureAssessmentSession } from "../services/assessmentSession";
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
  const navigate = useNavigate();
  const location = useLocation();
  const patient = location.state?.patient || null;
  const visit = location.state?.visit || null;
  const visitId = location.state?.visit_id || visit?.id || "";
  const [assessmentSessionId] = useState(() => location.state?.assessment_session_id || createAssessmentSessionId());
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [form, setForm] = useState(emptyForm);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(null);
  const [sessionReady, setSessionReady] = useState(false);

  useEffect(() => {
    if (!token || !patient?.id || !visitId) return;
    let active = true;
    ensureAssessmentSession(apiRequest, token, patient.id, visitId, assessmentSessionId)
      .then(() => { if (active) setSessionReady(true); })
      .catch((err) => { if (active) setError(err.message || "Unable to open the assessment session."); });
    return () => { active = false; };
  }, [assessmentSessionId, patient?.id, token, visitId]);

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
    <header className="vitals-header"><button type="button" className="vitals-back-button" onClick={() => navigate("/patient-symptoms", { state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId } })}><ArrowLeft size={18}/>Back to Symptoms</button><div className="vitals-heading"><div className="vitals-heading-icon"><Activity size={27}/></div><div><h1>Vital Signs</h1><p>Workflow step 3 · Record measurements against the same patient visit and assessment session.</p></div></div></header>
    <main className="vitals-content">
      <section className="vitals-info-card"><Activity size={21}/><div><strong>Patient Vital Signs Record</strong><p>Enter measured values exactly as observed and documented. Values are stored against this visit and are not used as inputs by the current SymbiPredict model.</p></div></section>
      {error && <div className="vitals-error" role="alert"><AlertCircle size={17}/>{error}</div>}
      {saved && <div className="vitals-info-card" role="status"><CheckCircle2 size={19}/><div><strong>Vital signs saved successfully</strong><p>Continue to review the patient's documented medical history. If no history is present, you can skip that section.</p></div></div>}
      <form className="vitals-form" onSubmit={submit} noValidate>
        <div className="vitals-section-heading"><h2>Patient Information</h2><p>Selected patient and visit context.</p></div>
        <div className="vitals-grid"><div className="vitals-field"><label>Patient Code</label><input value={patient?.patient_code || "No patient selected"} readOnly/></div><div className="vitals-field"><label>Patient Name</label><input value={patient ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim() : "No patient selected"} readOnly/></div><div className="vitals-field"><label>Visit ID</label><input value={visitId} readOnly placeholder="Create or continue visit first"/></div></div>
        {!visitId && <button type="button" className="vitals-reset" onClick={() => navigate("/create-visit")}>Select patient and create visit</button>}
        <div className="vitals-divider"/><div className="vitals-section-heading"><h2>Vital Sign Measurements</h2><p>Only enter available, measured values.</p></div>
        <div className="vitals-grid">{FIELDS.map(([key, label, unit, step]) => <div className="vitals-field" key={key}><label htmlFor={key}>{label} ({unit})</label><input id={key} name={key} type="number" step={step} value={form[key]} onChange={update} placeholder={`Enter ${label.toLowerCase()}`}/></div>)}</div>
        <div className="vitals-divider"/><div className="vitals-section-heading"><h2>Consciousness Assessment (AVPU)</h2><p>Record observed response according to your facility protocol.</p></div>
        <div className="vitals-field"><label htmlFor="avpu">AVPU Status</label><select id="avpu" name="avpu" value={form.avpu} onChange={update}><option value="">Not recorded</option><option value="A">A — Alert</option><option value="V">V — Responds to Voice</option><option value="P">P — Responds to Pain</option><option value="U">U — Unresponsive</option></select></div>
        <div className="vitals-actions"><button type="button" className="vitals-reset" onClick={() => { setForm(emptyForm); setSaved(null); setError(""); }} disabled={busy}><RotateCcw size={16}/>Clear Form</button><button type="submit" className="vitals-submit" disabled={busy || !visitId || !sessionReady}><Save size={17}/>{busy ? "Saving..." : !sessionReady ? "Opening assessment session..." : "Save Vital Signs"}</button></div>
      </form>
      {saved && <section className="vitals-review"><h2>Next workflow step</h2><p>Review any documented medical history. The next page can be skipped when no history is recorded.</p><button type="button" className="vitals-submit" onClick={() => navigate("/visit-medical-history", { state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId } })}><ArrowRight size={17}/>Continue to Medical History Review</button></section>}
    </main>
  </div></div>;
}
