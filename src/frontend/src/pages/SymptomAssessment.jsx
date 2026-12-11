import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, ArrowLeft, CheckCircle2, ClipboardList, RotateCcw, Save, Stethoscope } from "lucide-react";
import { apiRequest } from "../services/api";
import "./SymptomAssessment.css";
import "./NurseFormsTypography.css";

export default function SymptomAssessment() {
  const navigate = useNavigate();
  const location = useLocation();
  const patient = location.state?.patient || null;
  const visitId = location.state?.visit_id || location.state?.visit?.visit_id || location.state?.visit?.id || "";
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [form, setForm] = useState({ symptom_name: "", description: "", duration: "", severity: "", onset_date: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(null);

  const update = (event) => { const { name, value } = event.target; setForm(old => ({ ...old, [name]: value })); setError(""); setSaved(null); };
  const submit = async (event) => {
    event.preventDefault();
    if (!token) { navigate("/login", { replace: true }); return; }
    if (!patient?.id || !visitId) { setError("Select a registered patient and create or select a visit before recording symptoms."); return; }
    if (!form.symptom_name.trim() || !form.description.trim()) { setError("Symptom name and description are required."); return; }
    setBusy(true); setError("");
    try {
      const result = await apiRequest("/api/clinical/symptoms", {
        method: "POST", accessToken: token,
        body: {
          visit_id: visitId,
          symptom_name: form.symptom_name.trim(),
          description: form.description.trim(),
          duration: form.duration.trim() || null,
          severity: form.severity.trim() || null,
          onset_date: form.onset_date || null,
        },
      });
      setSaved(result.symptom || result);
    } catch (err) { setError(err.message || "Unable to save symptom record."); }
    finally { setBusy(false); }
  };

  const patientName = patient ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim() : "No patient selected";

  return <div className="symptom-page">
    <header className="symptom-topbar"><div className="symptom-brand"><div className="symptom-brand-icon"><Activity size={23}/></div><div><h2>IntelliTriage</h2><p>Clinical Triage Assistant</p></div></div><button type="button" className="symptom-back-button" onClick={() => navigate("/dashboard")}><ArrowLeft size={17}/>Dashboard</button></header>
    <main className="symptom-container">
      <header className="symptom-heading"><div><span className="symptom-eyebrow">PATIENT CARE / ASSESSMENT</span><h1>Patient Symptom Assessment</h1><p>Record patient-reported symptoms against the selected visit.</p></div><div className="symptom-heading-icon"><Stethoscope size={32}/></div></header>
      <div className="symptom-notice"><AlertCircle size={19}/><p>Record the patient's statements and observed facts accurately. This form does not independently diagnose disease or assign emergency urgency.</p></div>
      {error && <div className="symptom-notice" role="alert"><AlertCircle size={18}/><p>{error}</p></div>}
      {saved && <div className="symptom-notice symptom-success-notice" role="status"><CheckCircle2 size={19}/><p><strong>Symptom saved successfully.</strong> The record is now associated with this visit.</p></div>}
      <form className="symptom-form" onSubmit={submit} noValidate>
        <section className="symptom-section">
          <div className="symptom-section-heading"><div className="symptom-section-icon"><ClipboardList size={20}/></div><div><h2>Patient and Visit</h2><p>Confirm the selected record.</p></div></div>
          <div className="symptom-field"><label>Patient</label><input value={`${patientName}${patient?.patient_code ? ` — ${patient.patient_code}` : ""}`} readOnly placeholder="Select patient from Patient Records"/></div>
          <div className="symptom-field"><label>Visit ID</label><input value={visitId} readOnly placeholder="Create visit first"/></div>
          {!visitId && <button type="button" className="symptom-reset" onClick={() => navigate("/registered-patients")}>Select patient and create visit</button>}
        </section>
        <section className="symptom-section">
          <div className="symptom-section-heading"><div className="symptom-section-icon"><Activity size={20}/></div><div><h2>Symptom Details</h2><p>Enter the symptom information provided by the patient.</p></div></div>
          <div className="symptom-field"><label htmlFor="symptom_name">Symptom name *</label><input id="symptom_name" name="symptom_name" value={form.symptom_name} onChange={update} required placeholder="Enter reported symptom"/></div>
          <div className="symptom-field"><label htmlFor="description">Description *</label><textarea id="description" name="description" rows="4" value={form.description} onChange={update} required placeholder="Describe what the patient reports..."/></div>
          <div className="symptom-grid">
            <div className="symptom-field"><label htmlFor="duration">Duration</label><input id="duration" name="duration" value={form.duration} onChange={update} placeholder="As reported"/></div>
            <div className="symptom-field"><label htmlFor="onset_date">Onset date</label><input id="onset_date" name="onset_date" type="date" value={form.onset_date} onChange={update}/></div>
          </div>
          <div className="symptom-field"><label htmlFor="severity">Recorded severity</label><input id="severity" name="severity" value={form.severity} onChange={update} placeholder="Record source/protocol value"/><small>Do not use this free-text field as an automated triage category.</small></div>
        </section>
        <div className="symptom-form-footer"><p>* Required information. Saved to the selected visit.</p><div className="symptom-footer-actions"><button type="button" className="symptom-reset" disabled={busy} onClick={() => { setForm({ symptom_name: "", description: "", duration: "", severity: "", onset_date: "" }); setSaved(null); setError(""); }}><RotateCcw size={16}/>Clear</button><button type="submit" className="symptom-submit" disabled={busy || !visitId}><Save size={17}/>{busy ? "Saving..." : "Save Symptom"}</button></div></div>
      </form>
      {saved && <div className="symptom-review-warning">Continue to Vital Signs or Clinical Review using the same patient and visit context.</div>}
      <div className="symptom-footer-actions"><button className="symptom-reset" type="button" onClick={() => navigate("/vital-signs", { state: { patient, visit_id: visitId } })} disabled={!visitId}>Continue to Vital Signs</button><button className="symptom-submit" type="button" onClick={() => navigate("/nurse/clinical-review", { state: { patient, visit_id: visitId } })} disabled={!visitId}>Clinical Review</button></div>
    </main>
  </div>;
}
