import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, ArrowRight, CalendarDays, CheckCircle2, Clock3, Plus, RefreshCw, Search, UserRound, XCircle } from "lucide-react";
import { apiRequest } from "../services/api";
import "./VisitCreation_Workflow.css";

const getToken = () => sessionStorage.getItem("intellitriage_access_token") || "";
const patientName = (p = {}) => `${p.first_name || ""} ${p.last_name || ""}`.trim() || "Unnamed patient";
const formatDate = (v) => { if (!v) return "Date not recorded"; const d = new Date(v); return Number.isNaN(d.getTime()) ? "Date not recorded" : d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); };

function normaliseVisits(visits, patients) {
  const map = new Map(patients.map((p) => [String(p.id), p]));
  return visits.map((visit) => ({
    ...visit,
    id: visit.id || visit.visit_id,
    patient: visit.patient || map.get(String(visit.patient_id)) || null,
    // Rows created before the workflow migration are treated as legacy
    // until a nurse explicitly chooses one to continue.
    workflow_status: visit.workflow_status || "LEGACY",
    workflow_step: visit.workflow_step || "LEGACY_RECORD",
  })).filter((v) => v.id);
}

export default function VisitCreation() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [search, setSearch] = useState("");
  const [complaint, setComplaint] = useState("");
  const [visitType, setVisitType] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [claimingId, setClaimingId] = useState("");
  const [completingId, setCompletingId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    const accessToken = getToken();
    if (!accessToken) { navigate("/login", { replace: true }); return; }
    setLoading(true); setError("");
    try {
      const [patientResponse, visitResponse] = await Promise.all([
        apiRequest("/api/nurse/patients", { accessToken }),
        apiRequest("/api/nurse/visits", { accessToken }),
      ]);
      const nextPatients = Array.isArray(patientResponse?.patients) ? patientResponse.patients : [];
      const nextVisits = normaliseVisits(Array.isArray(visitResponse?.visits) ? visitResponse.visits : [], nextPatients);
      setPatients(nextPatients);
      setVisits(nextVisits);
    } catch (err) {
      setError(err.message || "Unable to load patients and visits.");
      if ([401, 403].includes(err.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally { setLoading(false); }
  }, [navigate]);

  useEffect(() => { void load(); }, [load]);

  const filteredPatients = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return patients;
    return patients.filter((p) => [patientName(p), p.patient_code, p.phone].some((v) => String(v || "").toLowerCase().includes(q)));
  }, [patients, search]);

  const selectedPatient = patients.find((p) => String(p.id) === String(selectedPatientId)) || null;
  const selectedVisits = visits.filter((v) => String(v.patient_id) === String(selectedPatientId)).sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));
  const activeVisit = selectedVisits.find((v) => v.workflow_status === "IN_PROGRESS") || null;
  const legacyVisits = selectedVisits.filter((v) => v.workflow_status === "LEGACY");
  const completedVisits = selectedVisits.filter((v) => ["COMPLETED", "CANCELLED"].includes(v.workflow_status));
  const canCreate = Boolean(selectedPatient && !activeVisit && legacyVisits.length === 0);

  const continueVisit = async (visit) => {
    if (!visit?.id || !selectedPatient) return;
    const accessToken = getToken();
    setError(""); setNotice("");
    if (visit.workflow_status === "LEGACY") {
      setClaimingId(visit.id);
      try {
        // Backend teammate must implement this atomic claim endpoint.
        await apiRequest(`/api/nurse/visits/${encodeURIComponent(visit.id)}/claim`, { method: "POST", accessToken });
      } catch (err) {
        setError(err.message || "Could not claim this existing visit. Ask the backend team to verify the visit workflow endpoint.");
        setClaimingId("");
        return;
      }
      setClaimingId("");
    }
    navigate("/patient-symptoms", { state: { patient: selectedPatient, visit_id: visit.id, visit, workflow_mode: "continue" } });
  };

  const completeLegacyVisit = async (visit) => {
    if (!visit?.id) return;
    const confirmed = window.confirm("Mark this pre-workflow visit as historical/completed? Only do this when you have confirmed it is not the current encounter.");
    if (!confirmed) return;
    setCompletingId(visit.id); setError(""); setNotice("");
    try {
      // Backend teammate must implement this explicit legacy-resolution endpoint.
      await apiRequest(`/api/nurse/visits/${encodeURIComponent(visit.id)}/complete`, { method: "POST", accessToken: getToken() });
      setNotice("The historical visit was marked completed. You can now create a new visit if the patient has a new encounter.");
      await load();
    } catch (err) {
      setError(err.message || "Unable to mark the legacy visit completed. Ask the backend team to verify the workflow endpoint.");
    } finally { setCompletingId(""); }
  };

  const createVisit = async (event) => {
    event.preventDefault();
    if (!selectedPatient) { setError("Select a patient first."); return; }
    if (!complaint.trim()) { setError("Chief complaint is required."); return; }
    if (!canCreate) { setError("An existing visit must be continued or resolved before creating another visit for this patient."); return; }
    const accessToken = getToken();
    setSaving(true); setError(""); setNotice("");
    try {
      const body = { patient_id: selectedPatient.id, chief_complaint: complaint.trim(), visit_type: visitType.trim() || null };
      const response = await apiRequest("/api/nurse/visits", { method: "POST", accessToken, body });
      const visit = response?.visit?.[0] || response?.visit || response?.data?.visit || null;
      const visitId = response?.visit_id || visit?.id || visit?.visit_id;
      if (!visitId) throw new Error("The backend did not return the saved visit ID.");
      const savedVisit = { ...(visit || {}), id: visitId, patient_id: selectedPatient.id, chief_complaint: complaint.trim(), workflow_status: "IN_PROGRESS" };
      navigate("/patient-symptoms", { state: { patient: selectedPatient, visit_id: visitId, visit: savedVisit, workflow_mode: "new" } });
    } catch (err) {
      setError(err.message || "Unable to create visit. If another nurse has opened a visit for this patient, continue that visit instead.");
    } finally { setSaving(false); }
  };

  return (
    <div className="visit-flow-page">
      <header className="visit-flow-header">
        <div><span className="visit-flow-eyebrow">NURSING WORKSPACE / ENCOUNTER CONTROL</span><h1>Create or Continue Patient Visit</h1><p>Use one shared in-progress visit for each patient encounter, even when another nurse continues the work.</p></div>
        <div className="visit-flow-actions"><button type="button" className="visit-flow-secondary" onClick={() => navigate("/dashboard")}>Back to Dashboard</button><button type="button" className="visit-flow-refresh" onClick={load} disabled={loading}><RefreshCw size={16} />{loading ? "Loading…" : "Refresh"}</button></div>
      </header>

      <section className="visit-flow-steps">
        {["Visit", "Symptoms", "Vitals", "Medical history", "Prediction"].map((step, index) => <div className="visit-flow-step" key={step}><span>{index + 1}</span><strong>{step}</strong>{index < 4 && <i />}</div>)}
      </section>

      {error && <div className="visit-flow-message error"><XCircle size={17} />{error}</div>}
      {notice && <div className="visit-flow-message success"><CheckCircle2 size={17} />{notice}</div>}

      <main className="visit-flow-layout">
        <section className="visit-flow-card visit-flow-patient-picker">
          <div className="visit-flow-card-title"><span className="visit-flow-icon"><UserRound size={20} /></span><div><h2>1. Select registered patient</h2><p>Choose the patient before deciding whether to continue or create a visit.</p></div></div>
          <label className="visit-flow-label" htmlFor="visit-patient-search">Search patients</label>
          <div className="visit-flow-search"><Search size={17} /><input id="visit-patient-search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by name, patient code or phone" /></div>
          <label className="visit-flow-label" htmlFor="visit-patient">Patient</label>
          <select id="visit-patient" value={selectedPatientId} onChange={(e) => { setSelectedPatientId(e.target.value); setShowCreateForm(false); setError(""); setNotice(""); }} disabled={loading}>
            <option value="">{loading ? "Loading patients…" : "Choose a registered patient"}</option>
            {filteredPatients.map((p) => <option value={p.id} key={p.id}>{p.patient_code || "No code"} — {patientName(p)}</option>)}
          </select>
          {selectedPatient && <div className="visit-flow-selected"><strong>{patientName(selectedPatient)}</strong><span>{selectedPatient.patient_code || "Patient code unavailable"}</span><small>{selectedPatient.phone || "Phone not recorded"}</small></div>}
          {!loading && patients.length === 0 && <div className="visit-flow-empty"><Users size={22} /><strong>No registered patients</strong><span>Register the patient before creating a visit.</span><button type="button" onClick={() => navigate("/patient-registration")}>Register patient <ArrowRight size={15} /></button></div>}
        </section>

        <section className="visit-flow-card visit-flow-encounter-card">
          <div className="visit-flow-card-title"><span className="visit-flow-icon"><CalendarDays size={20} /></span><div><h2>2. Choose the correct visit path</h2><p>The system checks existing visits for this patient first.</p></div></div>
          {!selectedPatient ? <div className="visit-flow-empty"><UserRound size={23} /><strong>Select a patient to continue</strong><span>Existing in-progress visits will appear here.</span></div> : activeVisit ? (
            <div className="visit-flow-existing"><span className="visit-flow-status active"><i />IN PROGRESS</span><h3>Continue existing visit</h3><p>This patient already has an open visit. Continue the same record; do not create another visit.</p><dl><div><dt>Chief complaint</dt><dd>{activeVisit.chief_complaint || "Not recorded"}</dd></div><div><dt>Created</dt><dd>{formatDate(activeVisit.created_at)}</dd></div><div><dt>Current step</dt><dd>{String(activeVisit.workflow_step || "VISIT_CREATED").replaceAll("_", " ")}</dd></div></dl><button type="button" className="visit-flow-primary" onClick={() => continueVisit(activeVisit)}>Continue this visit <ArrowRight size={16} /></button></div>
          ) : legacyVisits.length > 0 ? (
            <div className="visit-flow-existing"><span className="visit-flow-status legacy"><i />OLDER VISIT NEEDS REVIEW</span><h3>Existing visit record found</h3><p>This record predates the shared-workflow status. Select the correct existing encounter and continue it. A new visit is blocked until the existing record is resolved.</p><div className="visit-flow-legacy-list">{legacyVisits.slice(0, 5).map((visit) => <article key={visit.id}><div><strong>{visit.chief_complaint || "No chief complaint"}</strong><small>{formatDate(visit.created_at)} · {String(visit.workflow_step).replaceAll("_", " ")}</small></div><div className="visit-flow-legacy-actions"><button type="button" disabled={Boolean(claimingId) || Boolean(completingId)} onClick={() => continueVisit(visit)}>{claimingId === visit.id ? "Claiming…" : "Continue visit"}</button><button type="button" className="archive" disabled={Boolean(claimingId) || Boolean(completingId)} onClick={() => completeLegacyVisit(visit)}>{completingId === visit.id ? "Updating…" : "Mark historical"}</button></div></article>)}</div></div>
          ) : (
            <div className="visit-flow-new"><span className="visit-flow-status clear"><i />NO OPEN VISIT FOUND</span><h3>Start a new patient visit</h3><p>No in-progress visit exists for this patient. Create one encounter and use its Visit ID throughout the workflow.</p>{completedVisits.length > 0 && <div className="visit-flow-history-note"><Clock3 size={16} />{completedVisits.length} completed/closed previous visit(s) found. These records remain as history.</div>}
              {!showCreateForm ? <button type="button" className="visit-flow-primary" onClick={() => setShowCreateForm(true)}><Plus size={16} />Create new visit</button> : <form className="visit-flow-create-form" onSubmit={createVisit}><label>Chief complaint<input value={complaint} onChange={(e) => setComplaint(e.target.value)} maxLength={1000} placeholder="Enter the patient's stated chief complaint" required /></label><label>Visit type <span>(optional)</span><input value={visitType} onChange={(e) => setVisitType(e.target.value)} maxLength={100} placeholder="e.g. Initial / Follow-up" /></label><div className="visit-flow-form-actions"><button type="button" className="visit-flow-secondary" onClick={() => setShowCreateForm(false)} disabled={saving}>Cancel</button><button type="submit" className="visit-flow-primary" disabled={saving}>{saving ? "Creating visit…" : "Save visit and continue"}<ArrowRight size={16} /></button></div></form>}
            </div>
          )}
        </section>
      </main>

      <section className="visit-flow-guidance"><AlertTriangle size={18} /><div><strong>Shared encounter rule</strong><p>All nurses must continue the same IN_PROGRESS visit. A new visit can be created only after the previous encounter is marked COMPLETED or CANCELLED. The backend/database guard is required to enforce this across multiple nurses and simultaneous requests.</p></div></section>
    </div>
  );
}
