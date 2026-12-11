import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, CheckCircle2, ClipboardList, FileText, Save, ShieldAlert } from "lucide-react";
import { apiRequest } from "../services/api";
import "./MedicalHistory.css";

export default function MedicalHistory() {
  const navigate = useNavigate();
  const location = useLocation();
  const patient = location.state?.patient || null;
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [form, setForm] = useState({ condition_name: "", description: "", diagnosed_date: "", status: "" });
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    if (!patient?.id || !token) return () => { active = false; };
    setLoading(true);
    apiRequest(`/api/clinical/patients/${patient.id}/medical-history`, { accessToken: token })
      .then(result => { if (active) setHistory(result.medical_history || []); })
      .catch(err => { if (active) setError(err.message || "Unable to load medical history."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [patient?.id, token]);

  const update = (event) => { const { name, value } = event.target; setForm(old => ({ ...old, [name]: value })); setError(""); setMessage(""); };

  const submit = async (event) => {
    event.preventDefault();
    if (!token) { navigate("/login", { replace: true }); return; }
    if (!patient?.id) { setError("Select a registered patient before recording medical history."); return; }
    if (!form.condition_name.trim()) { setError("Condition name is required."); return; }
    if (form.diagnosed_date && new Date(`${form.diagnosed_date}T00:00:00`) > new Date(new Date().toDateString())) { setError("Diagnosis date cannot be in the future."); return; }
    setBusy(true); setError(""); setMessage("");
    try {
      await apiRequest("/api/clinical/medical-history", {
        method: "POST", accessToken: token,
        body: { patient_id: patient.id, condition_name: form.condition_name.trim(), description: form.description.trim() || null, diagnosed_date: form.diagnosed_date || null, status: form.status || null },
      });
      setMessage("Medical history record saved.");
      setForm({ condition_name: "", description: "", diagnosed_date: "", status: "" });
      const result = await apiRequest(`/api/clinical/patients/${patient.id}/medical-history`, { accessToken: token });
      setHistory(result.medical_history || []);
    } catch (err) { setError(err.message || "Unable to save medical history."); }
    finally { setBusy(false); }
  };

  return <div className="medical-history-page"><div className="medical-history-container">
    <header className="medical-history-header"><button className="medical-history-back" type="button" onClick={() => navigate("/dashboard")}><ArrowLeft size={17}/>Back to Dashboard</button><div className="medical-history-heading"><div className="medical-history-icon"><FileText size={26}/></div><div><h1>Medical History</h1><p>Record and review documented patient medical history.</p></div></div></header>
    <main className="medical-history-content">
      <section className="medical-history-info"><ClipboardList size={21}/><div><strong>Patient Medical History</strong><p>Record documented conditions from available patient records. This module does not infer or diagnose conditions.</p></div></section>
      {!patient && <section className="medical-history-warning"><strong>No patient selected</strong><p>Open this module from a registered patient record to attach history to the correct patient.</p><button type="button" onClick={() => navigate("/registered-patients")}>Select patient</button></section>}
      {error && <div className="medical-history-error" role="alert">{error}</div>}
      {message && <div className="medical-history-success" role="status"><CheckCircle2 size={17}/>{message}</div>}
      <form className="medical-history-form" onSubmit={submit}>
        <div className="medical-history-section-title"><h2>Selected Patient</h2><p>Patient identity is taken from the selected registration.</p></div>
        <div className="medical-history-grid"><div className="medical-history-field"><label>Patient Code</label><input readOnly value={patient?.patient_code || "No patient selected"}/></div><div className="medical-history-field"><label>Patient Name</label><input readOnly value={patient ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim() : ""}/></div></div>
        <div className="medical-history-divider"/><div className="medical-history-section-title"><h2>Condition Details</h2><p>Enter documented information only.</p></div>
        <div className="medical-history-field"><label htmlFor="condition_name">Condition name *</label><input id="condition_name" name="condition_name" value={form.condition_name} onChange={update} required placeholder="Documented condition name"/></div>
        <div className="medical-history-field"><label htmlFor="description">Description</label><textarea id="description" name="description" rows="4" value={form.description} onChange={update} placeholder="Additional documented details"/></div>
        <div className="medical-history-grid"><div className="medical-history-field"><label htmlFor="diagnosed_date">Diagnosis date</label><input id="diagnosed_date" name="diagnosed_date" type="date" value={form.diagnosed_date} onChange={update}/></div><div className="medical-history-field"><label htmlFor="status">Recorded status</label><input id="status" name="status" value={form.status} onChange={update} placeholder="e.g. active / resolved as documented"/></div></div>
        <div className="medical-history-actions"><button className="medical-history-submit" type="submit" disabled={busy || !patient?.id}><Save size={17}/>{busy ? "Saving..." : "Save Medical History"}</button></div>
      </form>
      <section className="medical-history-review"><h2>Existing Medical History</h2>{loading ? <p>Loading records...</p> : history.length ? <div className="medical-history-review-grid">{history.map(item => <div key={item.id}><span>{item.diagnosed_date || "Date not recorded"}</span><strong>{item.condition_name}</strong><p>{item.description || "No description"}</p><small>{item.status || "Status not recorded"}</small></div>)}</div> : <p>No medical history records are available for this patient.</p>}</section>
      <div className="medical-history-warning"><ShieldAlert size={17}/>Enter only documented medical history. Do not use this form to predict disease.</div>
    </main>
  </div></div>;
}
