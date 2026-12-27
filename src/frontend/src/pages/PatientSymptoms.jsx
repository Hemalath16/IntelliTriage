import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { Activity, ArrowLeft, ArrowRight, CheckCircle2, Plus, RefreshCw } from "lucide-react";
import { apiRequest } from "../services/api";
import BrandLogo from "../components/BrandLogo";
import PatientClinicalInformation from "../components/PatientClinicalInformation";
import { createAssessmentSessionId, ensureAssessmentSession } from "../services/assessmentSession";
import { isCanonicalUuid, patientMatchesVisit } from "../services/patientClinicalInformation";
import PatientVisitPicker from "../components/PatientVisitPicker";
import { useDashboardNavigate, useDashboardWorkflowState } from "./dashboards/DashboardSectionContext";
import "./PatientSymptoms.css";

const emptyForm = { symptom_name: "", description: "", duration: "", severity: "", onset_date: "" };
const formatDate = (v) => { if (!v) return "Not recorded"; const d = new Date(v); return Number.isNaN(d.getTime()) ? "Not recorded" : d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }); };

export default function PatientSymptoms() {
  const navigate = useDashboardNavigate();
  const location = useLocation();
  const workflowState = useDashboardWorkflowState() || location.state || {};
  const patient = workflowState.patient || null;
  const visit = workflowState.visit || null;
  const visitId = workflowState.visit_id || visit?.id || "";
  const patientId = patient?.id || "";
  const patientContextError = !isCanonicalUuid(patientId)
    ? "The selected patient does not have a valid patient record ID. Reopen the patient from Registered Patients."
    : !isCanonicalUuid(visitId)
      ? "The selected visit does not have a valid visit ID. Reopen it from Create Visit."
      : !patientMatchesVisit(patientId, visit?.patient_id)
        ? "The selected patient ID does not match this visit. Reopen the visit from the matching patient record."
        : "";
  const [assessmentSessionId, setAssessmentSessionId] = useState(() => workflowState.assessment_session_id || createAssessmentSessionId());
  const accessToken = sessionStorage.getItem("intellitriage_access_token");
  const [form, setForm] = useState(emptyForm);
  const [symptoms, setSymptoms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [sessionReady, setSessionReady] = useState(false);
  const [sessionLoading, setSessionLoading] = useState(false);
  const [sessionError, setSessionError] = useState("");
  const sessionOpeningRef = useRef(false);

  const openAssessmentSession = useCallback(async () => {
    if (!accessToken || patientContextError || !patientId || !visitId || sessionOpeningRef.current || sessionReady) return;
    sessionOpeningRef.current = true;
    setSessionLoading(true);
    setSessionError("");
    try {
      // Reuse the session that already holds this visit's symptoms (newest first).
      const saved = await apiRequest(`/api/clinical/visits/${encodeURIComponent(visitId)}/symptoms`, { accessToken });
      const sessionId = saved?.symptoms?.find((item) => item.assessment_session_id)?.assessment_session_id || assessmentSessionId;
      const response = await ensureAssessmentSession(apiRequest, accessToken, patientId, visitId, sessionId);
      const returnedSessionId = response?.assessment_session?.id || response?.assessment_session_id;
      setAssessmentSessionId(returnedSessionId || sessionId);
      setSessionReady(true);
    } catch (err) {
      setSessionError(err.message || "Unable to open the assessment session.");
    } finally {
      sessionOpeningRef.current = false;
      setSessionLoading(false);
    }
  }, [accessToken, assessmentSessionId, patientContextError, patientId, sessionReady, visitId]);

  useEffect(() => {
    if (!accessToken || !patientId || !visitId) return undefined;
    const timerId = window.setTimeout(() => { void openAssessmentSession(); }, 0);
    return () => window.clearTimeout(timerId);
  }, [accessToken, openAssessmentSession, patientId, visitId]);

  const loadSymptoms = useCallback(async () => {
    if (!accessToken) { navigate("/login", { replace: true }); return; }
    if (patientContextError) { setError(patientContextError); setLoading(false); return; }
    if (!sessionReady) return;
    setLoading(true); setError("");
    try {
      const result = await apiRequest(`/api/clinical/visits/${encodeURIComponent(visitId)}/symptoms?assessment_session_id=${encodeURIComponent(assessmentSessionId)}`, { accessToken });
      setSymptoms(Array.isArray(result?.symptoms) ? result.symptoms : []);
    } catch (err) {
      setError(err.message || "Unable to retrieve saved symptoms.");
    } finally { setLoading(false); }
  }, [accessToken, assessmentSessionId, navigate, patientContextError, sessionReady, visitId]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadSymptoms();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadSymptoms]);

  const update = (event) => { const { name, value } = event.target; setForm((old) => ({ ...old, [name]: value })); setError(""); setMessage(""); };

  const saveSymptom = async (event) => {
    event.preventDefault();
    if (patientContextError) { setError(patientContextError); return; }
    if (!form.symptom_name.trim()) { setError("Enter the symptom reported by the patient."); return; }
    setSaving(true); setError(""); setMessage("");
    try {
      const body = {
        visit_id: visitId,
        assessment_session_id: assessmentSessionId,
        symptom_name: form.symptom_name.trim(),
        description: form.description.trim() || null,
        duration: form.duration.trim() || null,
        severity: form.severity ? form.severity.trim().toLowerCase() : null,
        onset_date: form.onset_date || null,
      };
      await apiRequest("/api/clinical/symptoms", { method: "POST", accessToken, body });
      setForm(emptyForm);
      setMessage("Symptom saved to this patient visit.");
      await loadSymptoms();
    } catch (err) { setError(err.message || "Unable to save symptom."); }
    finally { setSaving(false); }
  };

  if (!patient || !visitId) {
    return <main className="patient-symptoms-page"><PatientVisitPicker title="Choose a patient before starting symptom assessment" onContinue={(selectedPatient) => navigate("/create-visit", { state: { patient: selectedPatient } })}/></main>;
  }

  if (patientContextError) {
    return <main className="patient-symptoms-page">
      <div className="patient-symptoms-alert error" role="alert">{patientContextError}</div>
      <button type="button" onClick={() => navigate("/create-visit")}>Reopen Create Visit</button>
    </main>;
  }

  return (
    <main className="patient-symptoms-page">
      <header className="patient-symptoms-header"><BrandLogo className="workflow-header-brand" compactOnMobile /><button type="button" onClick={() => navigate("/dashboard")}><ArrowLeft size={17}/> Dashboard</button><div><span>VISIT WORKFLOW · STEP 2</span><h1>Patient Symptom Assessment</h1><p>Record the symptoms actually reported or observed for this visit.</p></div><button type="button" onClick={loadSymptoms} disabled={loading}><RefreshCw size={16}/> Refresh</button></header>
      <section className="patient-symptoms-context"><div><small>PATIENT</small><strong>{`${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient"}</strong><span>{patient.patient_code || "Patient code unavailable"}</span></div><div><small>CHIEF COMPLAINT</small><strong>{visit?.chief_complaint || "Not recorded"}</strong><span>Visit ID: {visitId}</span></div></section>
      {error && <div className="patient-symptoms-alert error">{error}</div>}{sessionError && <div className="patient-symptoms-alert error" role="alert">{sessionError}</div>}{message && <div className="patient-symptoms-alert success"><CheckCircle2 size={17}/>{message}</div>}
      <PatientClinicalInformation key={patientId} patientId={patientId} editable />
      <section className="patient-symptoms-card">
        <div className="patient-symptoms-title"><Activity size={21}/><div><h2>Record reported symptoms</h2><p>Add symptoms as separate records. The saved symptom names are used by the research-only model; descriptions and vital signs are context, not model inputs.</p></div></div>
        <form onSubmit={saveSymptom} className="patient-symptoms-form">
          <label>Symptom name<input name="symptom_name" value={form.symptom_name} onChange={update} maxLength={160} placeholder="e.g. headache, fever, cough" required/></label>
          <label>Description / details<textarea name="description" value={form.description} onChange={update} rows={3} maxLength={1000} placeholder="Record the patient's description without adding an interpretation."/></label>
          <div className="patient-symptoms-form-grid"><label>Duration<input name="duration" value={form.duration} onChange={update} maxLength={100} placeholder="e.g. 2 days"/></label><label>Severity as reported<select name="severity" value={form.severity} onChange={update}><option value="">Not recorded</option><option value="mild">Mild</option><option value="moderate">Moderate</option><option value="severe">Severe</option><option value="unknown">Unknown</option></select></label><label>Onset date<input type="date" name="onset_date" value={form.onset_date} onChange={update}/></label></div>
          {sessionReady ? <button type="submit" className="patient-symptoms-primary" disabled={saving}>{saving ? <RefreshCw size={16}/> : <Plus size={16}/>} {saving ? "Saving symptom…" : "Save symptom"}</button> : <button type="button" className="patient-symptoms-primary" onClick={openAssessmentSession} disabled={sessionLoading}>{sessionLoading ? <RefreshCw size={16}/> : <Activity size={16}/>} {sessionLoading ? "Opening assessment session…" : "Open assessment session"}</button>}
        </form>
      </section>
      <section className="patient-symptoms-card">
        <div className="patient-symptoms-title"><CheckCircle2 size={21}/><div><h2>Symptoms saved for this visit</h2><p>{symptoms.length} saved record(s). Other nurses can continue adding to this same visit.</p></div></div>
        {loading ? <p className="patient-symptoms-empty">Loading saved symptoms…</p> : symptoms.length === 0 ? <p className="patient-symptoms-empty">No symptom records yet. Add at least one reported symptom before continuing to prediction.</p> : <div className="patient-symptoms-list">{symptoms.map((item, index) => <article key={item.id || `${item.symptom_name}-${index}`}><div><strong>{item.symptom_name}</strong><p>{item.description || "No additional description"}</p><small>{item.duration || "Duration not recorded"} · {item.severity || "Severity not recorded"} · Onset: {formatDate(item.onset_date)}</small></div></article>)}</div>}
      </section>
      <footer className="patient-symptoms-footer"><span>Next step</span><strong>Vital signs</strong><button type="button" onClick={() => navigate("/vital-signs", { state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId } })} disabled={loading || symptoms.length === 0}>Continue to Vital Signs <ArrowRight size={17}/></button></footer>
    </main>
  );
}
