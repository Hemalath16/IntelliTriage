import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Plus, RefreshCw, Send, Trash2 } from "lucide-react";
import { useDashboardNavigate } from "./dashboards/DashboardSectionContext";
import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./DiseaseManagement.css";

const token = () => sessionStorage.getItem("intellitriage_access_token") || "";
const menu = [
  { name: "Overview", path: "/dashboard" },
  { name: "My Patients", path: "/doctor/patients" },
  { name: "Disease Management", path: "/doctor/disease-management" },
  { name: "My Availability", path: "/doctor/availability" },
];

function statusLabel(value) {
  return value === "APPROVED" ? "Approved" : value === "REJECTED" ? "Rejected" : "Pending review";
}

export default function DoctorDiseaseManagement({ embedded = false }) {
  const navigate = useDashboardNavigate();
  const [submissions, setSubmissions] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [department, setDepartment] = useState("");
  const [symptoms, setSymptoms] = useState([""]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const staffName = (() => {
    try { return JSON.parse(sessionStorage.getItem("intellitriage_staff") || "{}").full_name || "Doctor"; }
    catch { return "Doctor"; }
  })();

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiRequest("/api/doctor/disease-submissions", { accessToken: token() });
      setSubmissions(response?.submissions || []);
      setDepartments(response?.department_options || []);
    } catch (err) {
      setError(err.message || "Unable to load your submissions.");
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    const timerId = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    const cleaned = symptoms.map((item) => item.trim()).filter(Boolean);
    if (!name.trim() || !department.trim() || cleaned.length === 0) {
      setError("Enter a disease name, requested department, and at least one symptom.");
      return;
    }
    const normalized = cleaned.map((item) => item.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim());
    if (new Set(normalized).size !== normalized.length) {
      setError("Remove duplicate symptoms before submitting.");
      return;
    }
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const response = await apiRequest("/api/doctor/disease-submissions", {
        method: "POST", accessToken: token(),
        body: { disease_name: name.trim(), description: description.trim(), department_requested: department.trim(), symptoms: cleaned },
      });
      setMessage(response?.message || "Disease submitted for administrator review.");
      setName(""); setDescription(""); setDepartment(""); setSymptoms([""]);
      await load();
    } catch (err) {
      setError(err.message || "Unable to submit disease.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <DashboardLayout embedded={embedded} role="Doctor" staffName={staffName} menuItems={menu}>
      <main className="disease-management-page">
        <button type="button" className="disease-back" onClick={() => navigate("/dashboard")}><ArrowLeft size={15} /> Dashboard</button>
        <header className="disease-page-heading"><div><span>DOCTOR WORKSPACE</span><h1>Disease Management</h1><p>Submit an academic disease suggestion for administrator review.</p></div></header>
        {error && <div className="disease-alert error" role="alert"><span>{error}</span><button type="button" onClick={load}>Retry</button></div>}
        {message && <p className="disease-alert success" role="status">{message}</p>}
        <section className="disease-card">
          <h2>Submit a disease</h2>
          <form className="disease-form" onSubmit={submit}>
            <label>Disease name<input value={name} onChange={(event) => setName(event.target.value)} maxLength={160} required /></label>
            <label>Short description<textarea value={description} onChange={(event) => setDescription(event.target.value)} maxLength={1000} rows={3} /></label>
            <label>Department requested<input list="doctor-disease-departments" value={department} onChange={(event) => setDepartment(event.target.value)} maxLength={120} required placeholder="Choose or request a department" /><datalist id="doctor-disease-departments">{departments.map((item) => <option key={item} value={item} />)}</datalist></label>
            <fieldset className="disease-symptoms"><legend>Symptoms</legend>
              {symptoms.map((item, index) => <div className="disease-symptom-row" key={`symptom-${index}`}>
                <input aria-label={`Symptom ${index + 1}`} value={item} onChange={(event) => setSymptoms((current) => current.map((value, row) => row === index ? event.target.value : value))} maxLength={120} placeholder="Enter a symptom" />
                {symptoms.length > 1 && <button type="button" className="disease-icon-button" aria-label={`Remove symptom ${index + 1}`} onClick={() => setSymptoms((current) => current.filter((_, row) => row !== index))}><Trash2 size={15} /></button>}
              </div>)}
              <button type="button" className="disease-secondary-button" disabled={symptoms.length >= 30} onClick={() => setSymptoms((current) => [...current, ""])}><Plus size={15} /> Add symptom</button>
            </fieldset>
            <button className="disease-primary-button" type="submit" disabled={saving}><Send size={15} /> {saving ? "Submitting…" : "Submit for review"}</button>
          </form>
        </section>
        <section className="disease-card">
          <div className="disease-section-heading"><h2>My submitted diseases</h2><button type="button" className="disease-secondary-button" onClick={load} disabled={loading}><RefreshCw size={15} /> Refresh</button></div>
          {loading ? <p className="disease-empty">Loading submissions…</p> : !submissions.length ? <p className="disease-empty">You have not submitted any diseases.</p> : <div className="disease-submission-list">
            {submissions.map((item) => <article className="disease-submission" key={item.id}>
              <div className="disease-submission-top"><div><h3>{item.disease_name}</h3><small>{item.department_requested} · {new Date(item.created_at).toLocaleDateString()}</small></div><span className={`disease-status ${String(item.review_status).toLowerCase()}`}>{statusLabel(item.review_status)}</span></div>
              {item.description && <p>{item.description}</p>}
              <small>{item.symptoms?.length || 0} symptoms: {(item.symptoms || []).map((symptom) => symptom.symptom_name).join(", ")}</small>
            </article>)}
          </div>}
        </section>
      </main>
    </DashboardLayout>
  );
}
