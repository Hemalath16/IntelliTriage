import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, ArrowRight, CalendarDays,ClipboardList,
  FileText, HeartPulse, RefreshCw, Search, ShieldAlert, ShieldCheck,
  Stethoscope, UserRound, Users
} from "lucide-react";
import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./NurseDashboard.css";

const menuItems = [
  { name: "Overview", icon: Activity },
  { name: "Patients", icon: Users, path: "/registered-patients" },
  { name: "Create Visit", icon: CalendarDays, path: "/registered-patients" },
  { name: "Symptom Assessment", icon: Stethoscope, path: "/symptom-assessment" },
  { name: "Vital Signs", icon: HeartPulse, path: "/vital-signs" },
  { name: "Clinical Review", icon: ShieldCheck, path: "/nurse/clinical-review" },
  { name: "Medical History", icon: FileText, path: "/medical-history" },
  { name: "Assessment History", icon: ClipboardList, path: "/assessment-history" },
];

const statusLabel = (value) => String(value || "STATUS_NOT_RECORDED").replaceAll("_", " ").toLowerCase();

function Metric({ icon: Icon, title, value, detail, tone }) {
  return <article className={`nurse-metric ${tone}`}>
    <span className="nurse-metric-icon"><Icon size={22} /></span>
    <div><span>{title}</span><strong>{value ?? "—"}</strong><small>{detail}</small></div>
  </article>;
}

export default function NurseDashboard({ staffName = "Nurse" }) {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [overview, setOverview] = useState(null);
  const [visits, setVisits] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!token) { navigate("/login", { replace: true }); return; }
    setLoading(true); setError("");
    try {
      const result = await apiRequest("/api/nurse/dashboard/overview", { accessToken: token });
      setOverview(result.overview || null);
      setVisits(result.recent_visits || []);
      setDoctors(result.doctors || []);
    } catch (err) {
      setError(err.message || "Unable to load nurse dashboard data.");
      if (err.status === 401 || err.status === 403) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally { setLoading(false); }
  }, [token, navigate]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void load();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [load]);

  const filteredDoctors = useMemo(() => doctors.filter((doctor) => {
    const q = search.trim().toLowerCase();
    const status = doctor.availability?.status || "STATUS_NOT_RECORDED";
    return (!q || [doctor.full_name, doctor.staff_code, doctor.specialization, doctor.qualification].join(" ").toLowerCase().includes(q)) &&
      (statusFilter === "all" || status === statusFilter);
  }), [doctors, search, statusFilter]);

  const openVisit = (visit) => {
    if (!visit?.patient?.id || !visit?.id) return;
    navigate("/symptom-assessment", { state: { patient: visit.patient, visit_id: visit.id, visit } });
  };

  const quickActions = [
    [Users, "Patient Records", "Find registered patients", "/registered-patients"],
    [CalendarDays, "Create Visit", "Choose a patient to start a visit", "/registered-patients"],
    [Stethoscope, "Symptoms", "Record reported symptoms", "/symptom-assessment"],
    [HeartPulse, "Vital Signs", "Save measurements and AVPU", "/vital-signs"],
    [ShieldCheck, "Clinical Review", "Review structured observations and triage candidates", "/nurse/clinical-review"],
    [ClipboardList, "Assessment History", "Review recorded assessments", "/assessment-history"],
  ];

  return <DashboardLayout role="Nurse" staffName={staffName} menuItems={menuItems}>
    <div className="nurse-home">
      <header className="nurse-hero">
        <div><span>NURSING / PATIENT CARE WORKSPACE</span><h1>Welcome back, {staffName}</h1>
          <p>Manage visits, save clinical information, review triage-support findings and locate approved doctors.</p>
        </div>
        <button type="button" onClick={load} disabled={loading}><RefreshCw size={16} className={loading ? "nurse-spin" : ""}/>{loading ? "Loading" : "Refresh"}</button>
      </header>

      {error && <div className="nurse-alert" role="alert"><ShieldAlert size={19}/><span>{error}</span><button type="button" onClick={load}>Retry</button></div>}

      <section className="nurse-metrics">
        <Metric icon={Users} title="Registered Patients" value={loading ? "—" : overview?.total_patients} detail="Patient records" tone="teal"/>
        <Metric icon={ClipboardList} title="Total Visits" value={loading ? "—" : overview?.total_visits} detail="Recorded visits" tone="blue"/>
        <Metric icon={CalendarDays} title="Today's Visits" value={loading ? "—" : overview?.today_visits} detail="Asia/Kolkata facility day" tone="orange"/>
        <Metric icon={Stethoscope} title="Approved Doctors" value={loading ? "—" : overview?.approved_doctors} detail="Approved profiles" tone="purple"/>
      </section>

      <section className="nurse-panel">
        <div className="nurse-section-title"><div><span>WORKSPACE</span><h2>Quick Actions</h2><p>Open a clinical or patient-management module.</p></div></div>
        <div className="nurse-actions-grid">
          {quickActions.map(([Icon, title, description, path]) => <button type="button" key={title} onClick={() => navigate(path)} className="nurse-action">
            <span><Icon size={22}/></span><strong>{title}</strong><p>{description}</p><em>Open module <ArrowRight size={14}/></em>
          </button>)}
        </div>
      </section>

      <section className="nurse-panel">
        <div className="nurse-section-title"><div><span>CLINICAL DECISION SUPPORT</span><h2>Triage and Clinical Review</h2><p>Current project capabilities and approval status.</p></div></div>
        <div className="nurse-clinical-grid">
          <article><span className="nurse-feature-icon"><Activity/></span><span className="nurse-pill pending">Draft / shadow mode</span><h3>Emergency Criteria Review</h3><p>The existing Adult IITT evaluator returns candidate matches and unresolved criteria for clinician review. It does not assign a final urgency category.</p><button type="button" onClick={() => navigate("/nurse/clinical-review")}>Open clinical review <ArrowRight size={14}/></button></article>
          <article><span className="nurse-feature-icon"><HeartPulse/></span><span className="nurse-pill disabled">Not enabled</span><h3>Disease Prediction</h3><p>No independently validated disease prediction model is configured. The dashboard will not generate unvalidated diagnoses or probabilities.</p><button type="button" onClick={() => navigate("/assessment-history")}>Review assessment history <ArrowRight size={14}/></button></article>
          <article><span className="nurse-feature-icon"><Stethoscope/></span><span className="nurse-pill available">Availability directory</span><h3>Doctor and Speciality Routing</h3><p>View approved doctors, their reported availability and any scheduled return time. Recommendations require a clinically approved speciality mapping.</p><button type="button" onClick={() => document.getElementById("nurse-doctor-directory")?.scrollIntoView({ behavior: "smooth" })}>View doctor directory <ArrowRight size={14}/></button></article>
        </div>
      </section>

      <section className="nurse-panel">
        <div className="nurse-section-title"><div><span>PATIENT CARE</span><h2>Recent Patient Visits</h2><p>Latest visits recorded in IntelliTriage.</p></div><button type="button" className="nurse-secondary" onClick={() => navigate("/registered-patients")}>Patient records <ArrowRight size={14}/></button></div>
        {loading ? <div className="nurse-empty">Loading visits...</div> : visits.length === 0 ? <div className="nurse-empty"><ClipboardList/><strong>No visits recorded yet</strong><button type="button" onClick={() => navigate("/registered-patients")}>Select a patient</button></div> : <div className="nurse-visits">
          {visits.map(visit => <article key={visit.id}><span className="nurse-visit-avatar"><UserRound/></span><div className="nurse-visit-copy"><strong>{`${visit.patient?.first_name || ""} ${visit.patient?.last_name || ""}`.trim() || "Patient"}</strong><small>{visit.patient?.patient_code || "Code unavailable"}</small><p>{visit.chief_complaint || "No chief complaint recorded"}</p></div><div className="nurse-visit-actions"><time>{visit.created_at ? new Date(visit.created_at).toLocaleString() : "Date unavailable"}</time><button type="button" onClick={() => openVisit(visit)}>Start assessment <ArrowRight size={14}/></button></div></article>)}
        </div>}
      </section>

      <section className="nurse-panel" id="nurse-doctor-directory">
        <div className="nurse-section-title"><div><span>CLINICAL TEAM</span><h2>Approved Doctor Directory</h2><p>Availability is based on the doctor's latest recorded status. It is not proof of real-time physical presence.</p></div><strong className="nurse-count">{doctors.length} doctors</strong></div>
        <div className="nurse-doctor-filters"><label><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search doctor, code or speciality..."/></label><select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}><option value="all">All availability statuses</option>{["AVAILABLE","BUSY","ON_BREAK","LATE","UNAVAILABLE","ON_CALL","STATUS_NOT_RECORDED"].map(s => <option key={s} value={s}>{statusLabel(s)}</option>)}</select></div>
        {loading ? <div className="nurse-empty">Loading approved doctors...</div> : filteredDoctors.length === 0 ? <div className="nurse-empty">No matching approved doctors.</div> : <div className="nurse-doctors">
          {filteredDoctors.map(doctor => <article key={doctor.user_id}><div className="nurse-doctor-top"><span className="nurse-doctor-avatar">{(doctor.full_name || "D").charAt(0).toUpperCase()}</span><span className={`nurse-doctor-status ${doctor.availability?.status || "unknown"}`}>{statusLabel(doctor.availability?.status)}</span></div><h3>{doctor.full_name || "Doctor"}</h3><p>{doctor.specialization || "Speciality not recorded"}</p><small>{doctor.qualification || "Qualification not recorded"}</small><div className="nurse-doctor-meta"><b>{doctor.staff_code || "Staff code unavailable"}</b>{doctor.availability?.expected_available_at && <span>Expected: {new Date(doctor.availability.expected_available_at).toLocaleString()}</span>}</div></article>)}
        </div>}
      </section>

      <aside className="nurse-safety"><ShieldCheck size={20}/><div><strong>Clinical safety and escalation</strong><p>Do not delay emergency escalation while searching for a particular specialist. The triage evaluator remains in draft/shadow mode until clinical approval. Doctor assignment is a workflow request and requires confirmation.</p></div></aside>
    </div>
  </DashboardLayout>;
}
