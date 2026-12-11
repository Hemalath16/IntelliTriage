import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowLeft, CheckCircle2, ClipboardCheck, RotateCcw, Save } from "lucide-react";
import { apiRequest } from "../services/api";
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

export default function VitalSigns() {
  const navigate = useNavigate();
  const location = useLocation();
  const patient = location.state?.patient || null;
  const visitId = location.state?.visit_id || location.state?.visit?.visit_id || location.state?.visit?.id || "";
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [form, setForm] = useState({ temperature: "", heart_rate: "", respiratory_rate: "", systolic_bp: "", diastolic_bp: "", oxygen_saturation: "", avpu: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(null);

  const update = (event) => { const { name, value } = event.target; setForm(old => ({ ...old, [name]: value })); setError(""); setSaved(null); };

  const submit = async (event) => {
    event.preventDefault();
    if (!token) { navigate("/login", { replace: true }); return; }
    if (!patient?.id || !visitId) { setError("Select a patient and create a visit before recording vital signs."); return; }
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
    setBusy(true); setError("");
    try {
      const result = await apiRequest(`/api/nurse/visits/${visitId}/vitals`, { method: "POST", accessToken: token, body });
      setSaved(result.vital_signs?.[0] || result.vital_signs || result);
    } catch (err) { setError(err.message || "Unable to save vital signs."); }
    finally { setBusy(false); }
  };

  return <div className="vitals-page"><div className="vitals-container">
    <header className="vitals-header"><button type="button" className="vitals-back-button" onClick={() => navigate("/dashboard")}><ArrowLeft size={18}/>Back to Dashboard</button><div className="vitals-heading"><div className="vitals-heading-icon"><Activity size={27}/></div><div><h1>Vital Signs</h1><p>Record measurements against the selected patient visit.</p></div></div></header>
    <main className="vitals-content">
      <section className="vitals-info-card"><Activity size={21}/><div><strong>Patient Vital Signs Record</strong><p>Enter measurements exactly as observed and documented. Values are stored without automatic diagnosis or urgency classification.</p></div></section>
      {error && <div className="vitals-error" role="alert"><AlertCircle size={17}/>{error}</div>}
      {saved && <div className="vitals-info-card" role="status"><CheckCircle2 size={19}/><div><strong>Vital signs saved successfully</strong><p>The measurements are associated with the selected visit.</p></div></div>}
      <form className="vitals-form" onSubmit={submit} noValidate>
        <div className="vitals-section-heading"><h2>Patient Information</h2><p>Selected patient and visit context.</p></div>
        <div className="vitals-grid"><div className="vitals-field"><label>Patient Code</label><input value={patient?.patient_code || "No patient selected"} readOnly/></div><div className="vitals-field"><label>Patient Name</label><input value={patient ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim() : "No patient selected"} readOnly/></div><div className="vitals-field"><label>Visit ID</label><input value={visitId} readOnly placeholder="Create visit first"/></div></div>
        {!visitId && <button type="button" className="vitals-reset" onClick={() => navigate("/registered-patients")}>Select patient and create visit</button>}
        <div className="vitals-divider"/><div className="vitals-section-heading"><h2>Vital Sign Measurements</h2><p>Only enter available, measured values.</p></div>
        <div className="vitals-grid">{FIELDS.map(([key, label, unit, step]) => <div className="vitals-field" key={key}><label htmlFor={key}>{label} ({unit})</label><input id={key} name={key} type="number" step={step} value={form[key]} onChange={update} placeholder={`Enter ${label.toLowerCase()}`}/></div>)}</div>
        <div className="vitals-divider"/><div className="vitals-section-heading"><h2>Consciousness Assessment (AVPU)</h2><p>Record observed response according to your clinical protocol.</p></div>
        <div className="vitals-field"><label htmlFor="avpu">AVPU Status</label><select id="avpu" name="avpu" value={form.avpu} onChange={update}><option value="">Not recorded</option><option value="A">A — Alert</option><option value="V">V — Responds to Voice</option><option value="P">P — Responds to Pain</option><option value="U">U — Unresponsive</option></select></div>
        <div className="vitals-actions"><button type="button" className="vitals-reset" onClick={() => { setForm({ temperature: "", heart_rate: "", respiratory_rate: "", systolic_bp: "", diastolic_bp: "", oxygen_saturation: "", avpu: "" }); setSaved(null); setError(""); }} disabled={busy}><RotateCcw size={16}/>Clear Form</button><button type="submit" className="vitals-submit" disabled={busy || !visitId}><Save size={17}/>{busy ? "Saving..." : "Save Vital Signs"}</button></div>
      </form>
      {saved && <section className="vitals-review"><h2>Saved Record</h2><p>Vital signs have been saved. Continue to structured clinical observations and the draft triage review.</p><button type="button" className="vitals-submit" onClick={() => navigate("/nurse/clinical-review", { state: { patient, visit_id: visitId } })}><ClipboardCheck size={17}/>Continue to Clinical Review</button></section>}
    </main>
  </div></div>;
}
