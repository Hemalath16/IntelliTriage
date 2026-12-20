import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  UserRound,
  Users,
  XCircle,
  History,
  ClipboardList,
} from "lucide-react";
import { apiRequest, API_BASE_URL } from "../services/api";
import { createAssessmentSessionId } from "../services/assessmentSession";
import "./VisitCreation_DailyPurpose.css";

const getToken = () => sessionStorage.getItem("intellitriage_access_token") || "";
const patientName = (item = {}) => `${item.first_name || ""} ${item.last_name || ""}`.trim() || "Unnamed patient";
const statusOf = (visit) => String(visit?.workflow_status || "LEGACY").toUpperCase();

function dateKeyInIndia(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const get = (type) => parts.find((part) => part.type === type)?.value || "";
  return `${get("year")}-${get("month")}-${get("day")}`;
}

function displayDate(value) {
  if (!value) return "Date not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date not recorded";
  return date.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function normalisePurpose(value) {
  return String(value || "").trim().toLowerCase().replace(/\s+/g, " ");
}

function errorText(error, action) {
  if (error instanceof TypeError || error?.message === "Failed to fetch") {
    return `Cannot connect to the IntelliTriage API at ${API_BASE_URL}. Confirm that Flask is running.`;
  }
  if (error?.status === 404 && action === "claim") {
    return "The backend claim endpoint is not installed. Ask the backend developer to add POST /api/nurse/visits/<visit_id>/claim.";
  }
  if (error?.status === 409) {
    return error.message || "A visit with the same purpose already exists for this patient today. Refresh the records.";
  }
  return error?.message || "The request could not be completed.";
}

export default function VisitCreation() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [search, setSearch] = useState("");
  const [purpose, setPurpose] = useState("");
  const [visitType, setVisitType] = useState("");
  const [mode, setMode] = useState("continue");
  const [loading, setLoading] = useState(true);
  const [patientError, setPatientError] = useState("");
  const [visitError, setVisitError] = useState("");
  const [saving, setSaving] = useState(false);
  const [claimingId, setClaimingId] = useState("");
  const [notice, setNotice] = useState("");

  const loadRecords = useCallback(async () => {
    const token = getToken();
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    setLoading(true);
    setPatientError("");
    setVisitError("");
    const [patientResult, visitResult] = await Promise.allSettled([
      apiRequest("/api/nurse/patients", { accessToken: token }),
      apiRequest("/api/nurse/visits", { accessToken: token }),
    ]);
    let authFailure = false;
    if (patientResult.status === "fulfilled") {
      setPatients(Array.isArray(patientResult.value?.patients) ? patientResult.value.patients : []);
    } else {
      setPatients([]);
      setPatientError(errorText(patientResult.reason, "patients"));
      authFailure ||= [401, 403].includes(patientResult.reason?.status);
    }
    if (visitResult.status === "fulfilled") {
      setVisits(Array.isArray(visitResult.value?.visits)
        ? visitResult.value.visits.map((visit) => ({ ...visit, id: visit.id || visit.visit_id }))
        : []);
    } else {
      setVisits([]);
      setVisitError(errorText(visitResult.reason, "visits"));
      authFailure ||= [401, 403].includes(visitResult.reason?.status);
    }
    if (authFailure) {
      sessionStorage.removeItem("intellitriage_access_token");
      sessionStorage.removeItem("intellitriage_refresh_token");
      sessionStorage.removeItem("intellitriage_staff");
      navigate("/login", { replace: true });
    }
    setLoading(false);
  }, [navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadRecords();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadRecords]);

  const filteredPatients = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return patients;
    return patients.filter((patient) => [
      patientName(patient), patient.patient_code, patient.phone,
    ].some((value) => String(value || "").toLowerCase().includes(query)));
  }, [patients, search]);

  const selectedPatient = patients.find((patient) => String(patient.id) === String(selectedPatientId)) || null;
  const patientVisits = useMemo(() => visits
    .filter((visit) => String(visit.patient_id) === String(selectedPatientId))
    .sort((a, b) => new Date(b.visit_date || b.created_at || 0) - new Date(a.visit_date || a.created_at || 0)),
  [visits, selectedPatientId]);

  const activeVisits = patientVisits.filter((visit) => ["IN_PROGRESS", "LEGACY"].includes(statusOf(visit)));
  const todayKey = dateKeyInIndia(new Date());
  const duplicateToday = useMemo(() => {
    const key = normalisePurpose(purpose);
    if (!key || !selectedPatientId) return null;
    return patientVisits.find((visit) =>
      normalisePurpose(visit.chief_complaint) === key &&
      dateKeyInIndia(visit.visit_date || visit.created_at) === todayKey
    ) || null;
  }, [purpose, patientVisits, selectedPatientId, todayKey]);

  const openSymptoms = (visit, workflowMode) => {
    navigate("/patient-symptoms", {
      state: {
        patient: selectedPatient,
        visit_id: visit.id,
        visit,
        assessment_session_id: createAssessmentSessionId(),
        workflow_mode: workflowMode,
      },
    });
  };

  const continueVisit = async (visit) => {
    if (!visit?.id || !selectedPatient) return;
    const status = statusOf(visit);
    if (!["IN_PROGRESS", "LEGACY"].includes(status)) return;
    setClaimingId(visit.id);
    setVisitError("");
    setNotice("");
    try {
      // IN_PROGRESS visits are shared and can be opened by another nurse.
      // LEGACY visits require the backend claim operation to register workflow tracking.
      if (status === "LEGACY") {
        await apiRequest(`/api/nurse/visits/${encodeURIComponent(visit.id)}/claim`, {
          method: "POST",
          accessToken: getToken(),
          body: {
            patient_id: selectedPatient.id,
          },
        });
      }
      openSymptoms(visit, "continue");
    } catch (error) {
      setVisitError(errorText(error, "claim"));
    } finally {
      setClaimingId("");
    }
  };

  const createVisit = async (event) => {
    event.preventDefault();
    if (!selectedPatient) {
      setVisitError("Select a registered patient first.");
      return;
    }
    if (!purpose.trim()) {
      setVisitError("Enter the patient's stated visit purpose or chief complaint.");
      return;
    }
    if (duplicateToday) {
      setVisitError("This patient already has a visit with the same purpose today. Continue the existing record instead of creating a duplicate.");
      return;
    }
    setSaving(true);
    setVisitError("");
    setNotice("");
    try {
      const response = await apiRequest("/api/nurse/visits", {
        method: "POST",
        accessToken: getToken(),
        body: {
          patient_id: selectedPatient.id,
          chief_complaint: purpose.trim(),
          visit_type: visitType.trim() || null,
        },
      });
      const savedVisit = response?.visit?.[0] || response?.visit || response?.data?.visit || null;
      const visitId = response?.visit_id || savedVisit?.id || savedVisit?.visit_id;
      if (!visitId) throw new Error("The backend did not return the saved Visit ID.");
      const nextVisit = {
        ...(savedVisit || {}),
        id: visitId,
        patient_id: selectedPatient.id,
        chief_complaint: purpose.trim(),
        workflow_status: savedVisit?.workflow_status || "IN_PROGRESS",
        workflow_step: savedVisit?.workflow_step || "VISIT_CREATED",
      };
      openSymptoms(nextVisit, "new");
    } catch (error) {
      setVisitError(errorText(error, "create"));
      // Refresh so that a duplicate inserted by another nurse appears immediately.
      if (error?.status === 409) await loadRecords();
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="visit-day-page">
      <header className="visit-day-header">
        <div>
          <span className="visit-day-kicker">NURSING WORKSPACE / ENCOUNTER MANAGEMENT</span>
          <h1>Create or Continue Patient Visit</h1>
          <p>Reuse the same patient encounter when continuing work. A matching visit purpose can only be created once per calendar day.</p>
        </div>
        <div className="visit-day-header-actions">
          <button type="button" className="visit-day-secondary" onClick={() => navigate("/dashboard")}>Back to Dashboard</button>
          <button type="button" className="visit-day-refresh" onClick={loadRecords} disabled={loading}><RefreshCw size={16} />{loading ? "Refreshing…" : "Refresh"}</button>
        </div>
      </header>

      <section className="visit-day-stepper" aria-label="Visit workflow">
        {["Visit", "Symptoms", "Vital signs", "Medical history", "Prediction & doctor"].map((step, index) => (
          <div className="visit-day-step" key={step}><span>{index + 1}</span><strong>{step}</strong>{index < 4 && <i />}</div>
        ))}
      </section>

      {patientError && <div className="visit-day-alert error"><AlertCircle size={17} /><div><strong>Patient records could not be loaded</strong><span>{patientError}</span></div><button type="button" onClick={loadRecords}>Retry</button></div>}
      {visitError && <div className="visit-day-alert error"><XCircle size={17} /><div><strong>Visit action needs attention</strong><span>{visitError}</span></div><button type="button" onClick={loadRecords}>Refresh</button></div>}
      {notice && <div className="visit-day-alert success"><CheckCircle2 size={17} /><span>{notice}</span></div>}

      <section className="visit-day-patient-card">
        <div className="visit-day-section-title"><span><Users size={20} /></span><div><small>STEP 1 / PATIENT</small><h2>Select registered patient</h2><p>Patient identity remains the same across all nurses and all visits.</p></div></div>
        <div className="visit-day-patient-grid">
          <label className="visit-day-search"><span>Search by name, patient code or phone</span><div><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search patient…" /></div></label>
          <label><span>Patient record</span><select value={selectedPatientId} onChange={(event) => { setSelectedPatientId(event.target.value); setPurpose(""); setVisitType(""); setVisitError(""); setNotice(""); setMode("continue"); }} disabled={loading || Boolean(patientError)}><option value="">{loading ? "Loading patients…" : "Choose patient"}</option>{filteredPatients.map((patient) => <option key={patient.id} value={patient.id}>{patient.patient_code || "No code"} — {patientName(patient)}</option>)}</select></label>
          {selectedPatient && <article className="visit-day-patient-summary"><span><UserRound size={21} /></span><div><strong>{patientName(selectedPatient)}</strong><small>{selectedPatient.patient_code || "Patient code unavailable"} · {selectedPatient.phone || "Phone not recorded"}</small></div><b>Selected</b></article>}
          {!loading && !patientError && patients.length === 0 && <div className="visit-day-empty"><Users size={20} /><strong>No registered patients found</strong><span>Register the patient before creating a visit.</span><button type="button" onClick={() => navigate("/patient-registration")}>Register patient <ArrowRight size={14} /></button></div>}
        </div>
      </section>

      <section className="visit-day-encounter-card">
        <div className="visit-day-section-title"><span><CalendarDays size={20} /></span><div><small>STEP 2 / ENCOUNTER</small><h2>Choose how to proceed</h2><p>Continue an existing encounter or start a new purpose for today.</p></div></div>

        {!selectedPatient ? (
          <div className="visit-day-empty"><UserRound size={25} /><strong>Select a patient first</strong><span>The patient's existing visits and same-day duplicate check will appear here.</span></div>
        ) : (
          <>
            <div className="visit-day-toggle" role="tablist" aria-label="Visit action">
              <button type="button" role="tab" aria-selected={mode === "continue"} className={mode === "continue" ? "selected" : ""} onClick={() => { setMode("continue"); setVisitError(""); }}><History size={16} />Continue Existing Visit <span>{activeVisits.length}</span></button>
              <button type="button" role="tab" aria-selected={mode === "new"} className={mode === "new" ? "selected" : ""} onClick={() => { setMode("new"); setVisitError(""); }}><Plus size={16} />Create New Visit</button>
            </div>

            {mode === "continue" ? (
              <div className="visit-day-existing-list">
                {activeVisits.length === 0 ? (
                  <div className="visit-day-empty"><ClipboardList size={24} /><strong>No visit is available to continue</strong><span>Choose Create New Visit to start a new purpose. Completed visits remain in history.</span><button type="button" onClick={() => setMode("new")}>Create new visit <ArrowRight size={14} /></button></div>
                ) : activeVisits.map((visit) => (
                  <article className="visit-day-visit-row" key={visit.id}>
                    <div className="visit-day-visit-main"><span className={`visit-day-status ${statusOf(visit).toLowerCase()}`}>{statusOf(visit).replaceAll("_", " ")}</span><strong>{visit.chief_complaint || "Purpose not recorded"}</strong><small>{displayDate(visit.visit_date || visit.created_at)} · Visit ID: {visit.id}</small><small>Last saved step: {String(visit.workflow_step || "VISIT_CREATED").replaceAll("_", " ")}</small></div>
                    <button type="button" className="visit-day-primary" disabled={Boolean(claimingId)} onClick={() => continueVisit(visit)}>{claimingId === visit.id ? "Opening…" : "Continue this visit"}<ArrowRight size={15} /></button>
                  </article>
                ))}
              </div>
            ) : (
              <div className="visit-day-new-panel">
                <div className="visit-day-new-intro"><span className="visit-day-status clear">NEW ENCOUNTER</span><h3>Create a visit for the selected patient</h3><p>Same patient + same purpose + same India calendar date is blocked. A different purpose today or the same purpose on another date is allowed.</p></div>
                <form className="visit-day-create-form" onSubmit={createVisit}>
                  <label>Visit purpose / chief complaint<input value={purpose} onChange={(event) => { setPurpose(event.target.value); setVisitError(""); }} maxLength={1000} placeholder="Enter the patient's stated purpose or chief complaint" required /></label>
                  <label>Visit type <small>Optional</small><input value={visitType} onChange={(event) => setVisitType(event.target.value)} maxLength={100} placeholder="e.g. Initial / Follow-up" /></label>
                  {duplicateToday && <div className="visit-day-duplicate-warning"><AlertCircle size={17} /><div><strong>Same purpose already recorded today</strong><span>{duplicateToday.chief_complaint} · {displayDate(duplicateToday.visit_date || duplicateToday.created_at)}</span><small>Open the existing visit from the Continue Existing Visit tab. A new duplicate will not be created.</small></div></div>}
                  <div className="visit-day-form-footer"><span>Today's date: {new Date().toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric" })} (IST)</span><button type="submit" className="visit-day-primary" disabled={saving || !purpose.trim() || Boolean(duplicateToday)}>{saving ? "Creating…" : "Create visit and continue"}<ArrowRight size={15} /></button></div>
                </form>
              </div>
            )}
          </>
        )}
      </section>

      {selectedPatient && patientVisits.length > 0 && (
        <section className="visit-day-history-card">
          <div className="visit-day-section-title"><span><Clock3 size={19} /></span><div><small>ENCOUNTER HISTORY</small><h2>Previous visits</h2><p>Historical records are retained. You may create another visit on a different calendar day or for a different purpose.</p></div></div>
          <div className="visit-day-history-list">
            {patientVisits.map((visit) => (
              <article key={visit.id}><div><strong>{visit.chief_complaint || "Purpose not recorded"}</strong><small>{displayDate(visit.visit_date || visit.created_at)} · {statusOf(visit)}</small></div><span>{dateKeyInIndia(visit.visit_date || visit.created_at) === todayKey ? "Today" : "Previous date"}</span></article>
            ))}
          </div>
        </section>
      )}

      <section className="visit-day-rule"><ShieldCheck size={19} /><div><strong>Daily duplicate protection</strong><p>For each patient, the same normalized chief complaint cannot be created more than once on the same Asia/Kolkata calendar date. The same purpose is allowed on a later date. Different purposes can be recorded on the same date. The backend and database migration must enforce this rule for all nurses, including simultaneous submissions.</p></div></section>
    </main>
  );
}
