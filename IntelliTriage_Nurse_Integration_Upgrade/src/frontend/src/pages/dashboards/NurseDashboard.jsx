import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  FileText,
  HeartPulse,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
  UserRound,
  Users,
  XCircle,
} from "lucide-react";
import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./NurseDashboard.css";

const MENU_ITEMS = [
  { name: "Overview", icon: Activity },
  { name: "Patients", icon: Users, path: "/registered-patients" },
  { name: "Create Visit", icon: CalendarDays, path: "/registered-patients" },
  { name: "Symptom Assessment", icon: Stethoscope, path: "/symptom-assessment" },
  { name: "Vital Signs", icon: HeartPulse, path: "/vital-signs" },
  { name: "Clinical Review", icon: ShieldCheck, path: "/nurse/clinical-review" },
  { name: "Medical History", icon: FileText, path: "/medical-history" },
  { name: "Assessment History", icon: ClipboardList, path: "/assessment-history" },
];

const STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "AVAILABLE", label: "Available" },
  { value: "BUSY", label: "Busy" },
  { value: "ON_BREAK", label: "On break" },
  { value: "LATE", label: "Late" },
  { value: "UNAVAILABLE", label: "Unavailable" },
  { value: "ON_CALL", label: "On call" },
  { value: "STATUS_NOT_RECORDED", label: "Not recorded" },
  { value: "ASSIGNMENT_PENDING", label: "Assignment pending" },
  { value: "ASSIGNED", label: "Assigned" },
  { value: "OUTSIDE_SHIFT", label: "Outside shift" },
  { value: "NO_SCHEDULE", label: "No schedule" },
];

const STATUS_LABELS = {
  AVAILABLE: "Available",
  BUSY: "Busy",
  ON_BREAK: "On break",
  LATE: "Late",
  UNAVAILABLE: "Unavailable",
  ON_CALL: "On call",
  STATUS_NOT_RECORDED: "Not recorded",
  ASSIGNMENT_PENDING: "Assignment pending",
  ASSIGNED: "Assigned",
  OUTSIDE_SHIFT: "Outside shift",
  NO_SCHEDULE: "No schedule",
};

function formatDate(value) {
  if (!value) return "Date not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date not recorded";
  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function patientName(patient) {
  return `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() || "Patient name unavailable";
}

function MetricCard({ icon: Icon, title, value, detail, tone }) {
  return (
    <article className={`nurse-metric-card ${tone}`}>
      <span className="nurse-metric-icon"><Icon size={22} /></span>
      <div className="nurse-metric-copy">
        <span>{title}</span>
        <strong>{value ?? "—"}</strong>
        <small>{detail}</small>
      </div>
    </article>
  );
}

function ActionCard({ icon: Icon, title, description, onClick }) {
  return (
    <button type="button" className="nurse-action-card" onClick={onClick}>
      <span className="nurse-action-icon"><Icon size={21} /></span>
      <strong>{title}</strong>
      <p>{description}</p>
      <em>Open module <ArrowRight size={15} /></em>
    </button>
  );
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
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    setLoading(true);
    setError("");
    try {
      const result = await apiRequest("/api/nurse/dashboard/overview", {
        accessToken: token,
      });
      setOverview(result.overview || null);
      setVisits(Array.isArray(result.recent_visits) ? result.recent_visits : []);
      setDoctors(Array.isArray(result.doctors) ? result.doctors : []);
    } catch (err) {
      setError(err.message || "Unable to load Nurse Dashboard information.");
      if (err.status === 401 || err.status === 403) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally {
      setLoading(false);
    }
  }, [token, navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  const filteredDoctors = useMemo(() => {
    const query = search.trim().toLowerCase();
    return doctors.filter((doctor) => {
      const status = doctor.availability?.routing_status || doctor.availability?.status || "STATUS_NOT_RECORDED";
      const matchesStatus = statusFilter === "all" || status === statusFilter;
      const searchText = [
        doctor.full_name,
        doctor.staff_code,
        doctor.specialization,
        doctor.qualification,
      ].join(" ").toLowerCase();
      return matchesStatus && (!query || searchText.includes(query));
    });
  }, [doctors, search, statusFilter]);

  const openVisit = (visit) => {
    if (!visit?.patient?.id || !visit?.id) return;
    navigate("/symptom-assessment", {
      state: {
        patient: visit.patient,
        visit_id: visit.id,
        visit,
      },
    });
  };

  const quickActions = [
    [Users, "Patient records", "Find a registered patient and open their record.", "/registered-patients"],
    [CalendarDays, "Create a visit", "Select a patient and start a new visit.", "/registered-patients"],
    [Stethoscope, "Symptom assessment", "Save patient-reported symptoms to a visit.", "/symptom-assessment"],
    [HeartPulse, "Vital signs", "Save measured values and AVPU observations.", "/vital-signs"],
    [ShieldCheck, "Clinical review", "Record structured observations and run draft review.", "/nurse/clinical-review"],
    [ClipboardList, "Assessment history", "Review previously recorded assessments.", "/assessment-history"],
  ];

  return (
    <DashboardLayout role="Nurse" staffName={staffName} menuItems={MENU_ITEMS}>
      <div className="nurse-home">
        <header className="nurse-hero">
          <div>
            <span className="nurse-eyebrow">NURSING / PATIENT CARE WORKSPACE</span>
            <h1>Welcome back, {staffName}</h1>
            <p>Manage visits, save clinical information, review triage-support findings and locate approved doctors.</p>
          </div>
          <button type="button" className="nurse-refresh-button" onClick={load} disabled={loading}>
            <RefreshCw size={17} className={loading ? "nurse-spin" : ""} />
            {loading ? "Refreshing" : "Refresh dashboard"}
          </button>
        </header>

        {error && (
          <div className="nurse-alert" role="alert">
            <ShieldAlert size={19} />
            <span>{error}</span>
            <button type="button" onClick={load}>Retry</button>
          </div>
        )}

        <section className="nurse-metrics" aria-label="Nursing overview statistics">
          <MetricCard icon={Users} title="Registered patients" value={loading ? "—" : overview?.total_patients} detail="Patient registration records" tone="teal" />
          <MetricCard icon={ClipboardList} title="Total visits" value={loading ? "—" : overview?.total_visits} detail="Recorded patient visits" tone="blue" />
          <MetricCard icon={CalendarDays} title="Today's visits" value={loading ? "—" : overview?.today_visits} detail={`Facility timezone: ${overview?.today_visits_timezone || "Asia/Kolkata"}`} tone="orange" />
          <MetricCard icon={Stethoscope} title="Approved doctors" value={loading ? "—" : overview?.approved_doctors} detail="Approved doctor profiles" tone="purple" />
        </section>

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div><span>WORKSPACE</span><h2>Quick actions</h2><p>Open the patient-care modules you use most often.</p></div>
          </div>
          <div className="nurse-actions-grid">
            {quickActions.map(([Icon, title, description, path]) => (
              <ActionCard key={title} icon={Icon} title={title} description={description} onClick={() => navigate(path)} />
            ))}
          </div>
        </section>

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div><span>CLINICAL DECISION SUPPORT</span><h2>Triage and clinical review</h2><p>Current capabilities and their clinical approval status.</p></div>
          </div>
          <div className="nurse-clinical-grid">
            <article>
              <span className="nurse-feature-icon"><Activity size={22} /></span>
              <span className="nurse-status-badge pending">Draft / shadow mode</span>
              <h3>Emergency criteria review</h3>
              <p>The existing Adult IITT evaluator identifies candidate matches, unresolved criteria and missing information for clinician review. It does not assign a final urgency category.</p>
              <button type="button" onClick={() => navigate("/nurse/clinical-review")}>Open clinical review <ArrowRight size={15} /></button>
            </article>
            <article>
              <span className="nurse-feature-icon disease"><HeartPulse size={22} /></span>
              <span className="nurse-status-badge disabled">Not enabled</span>
              <h3>Disease prediction</h3>
              <p>No independently validated disease prediction model is configured. IntelliTriage does not generate unvalidated diagnoses or disease probabilities.</p>
              <button type="button" onClick={() => navigate("/assessment-history")}>Review assessment history <ArrowRight size={15} /></button>
            </article>
            <article>
              <span className="nurse-feature-icon doctor"><Stethoscope size={22} /></span>
              <span className="nurse-status-badge available">Directory available</span>
              <h3>Doctor and speciality routing</h3>
              <p>Recommendations use approved speciality mappings and recorded availability. A nurse must confirm the doctor assignment request.</p>
              <button type="button" onClick={() => document.getElementById("nurse-doctor-directory")?.scrollIntoView({ behavior: "smooth", block: "start" })}>View doctor directory <ArrowRight size={15} /></button>
            </article>
          </div>
        </section>

        <section className="nurse-panel">
          <div className="nurse-section-heading">
            <div><span>PATIENT CARE</span><h2>Recent patient visits</h2><p>Latest visits recorded in IntelliTriage.</p></div>
            <button type="button" className="nurse-secondary-button" onClick={() => navigate("/registered-patients")}>Patient records <ArrowRight size={15} /></button>
          </div>
          {loading ? (
            <div className="nurse-empty">Loading recent visits…</div>
          ) : visits.length === 0 ? (
            <div className="nurse-empty"><ClipboardList size={27} /><strong>No visits recorded yet</strong><span>Create a visit from a registered patient record.</span><button type="button" onClick={() => navigate("/registered-patients")}>Select a patient</button></div>
          ) : (
            <div className="nurse-visits">
              {visits.map((visit) => (
                <article key={visit.id}>
                  <span className="nurse-visit-avatar"><UserRound size={21} /></span>
                  <div className="nurse-visit-copy">
                    <strong>{patientName(visit.patient)}</strong>
                    <small>{visit.patient?.patient_code || "Patient code unavailable"}</small>
                    <p>{visit.chief_complaint || "No chief complaint recorded"}</p>
                  </div>
                  <div className="nurse-visit-actions">
                    <time>{formatDate(visit.created_at)}</time>
                    <button type="button" onClick={() => openVisit(visit)} disabled={!visit.patient?.id}>Start assessment <ArrowRight size={14} /></button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        <section className="nurse-panel" id="nurse-doctor-directory">
          <div className="nurse-section-heading">
            <div><span>CLINICAL TEAM</span><h2>Approved doctor directory</h2><p>Operational availability is based on the latest recorded doctor or administrator update.</p></div>
            <strong className="nurse-count">{loading ? "—" : doctors.length} doctors</strong>
          </div>
          <div className="nurse-doctor-toolbar">
            <label className="nurse-doctor-search"><Search size={18} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search doctor, staff code or speciality…" aria-label="Search approved doctors" />{search && <button type="button" onClick={() => setSearch("")} aria-label="Clear doctor search"><XCircle size={16} /></button>}</label>
            <div className="nurse-status-toggles" role="group" aria-label="Filter doctors by availability">
              {STATUS_FILTERS.map((item) => (
                <button type="button" key={item.value} className={`nurse-filter-toggle ${statusFilter === item.value ? "active" : ""} ${item.value.toLowerCase()}`} aria-pressed={statusFilter === item.value} onClick={() => setStatusFilter(item.value)}>{item.label}</button>
              ))}
            </div>
          </div>
          {loading ? (
            <div className="nurse-empty">Loading approved doctors…</div>
          ) : filteredDoctors.length === 0 ? (
            <div className="nurse-empty"><Stethoscope size={27} /><strong>No matching approved doctors</strong><span>Change the search term or availability filter.</span></div>
          ) : (
            <div className="nurse-doctors">
              {filteredDoctors.map((doctor) => {
                const status = doctor.availability?.routing_status || doctor.availability?.status || "STATUS_NOT_RECORDED";
                const label = STATUS_LABELS[status] || "Not recorded";
                return (
                  <article key={doctor.user_id} className="nurse-doctor-card">
                    <div className="nurse-doctor-top">
                      <span className="nurse-doctor-avatar">{(doctor.full_name || "D").charAt(0).toUpperCase()}</span>
                      <span className={`nurse-doctor-status ${status.toLowerCase()}`}><i />{label}</span>
                    </div>
                    <h3>{doctor.full_name || "Doctor"}</h3>
                    <p>{doctor.specialization || "Speciality not recorded"}</p>
                    <small>{doctor.qualification || "Qualification not recorded"}</small>
                    <div className="nurse-doctor-meta"><b>{doctor.staff_code || "Staff code unavailable"}</b>
                      {doctor.availability?.routing_note && <span>{doctor.availability.routing_note}</span>}
                      {doctor.availability?.expected_available_at && <span>Expected availability: {formatDate(doctor.availability.expected_available_at)}</span>}
                      {doctor.availability?.reason && <span>{doctor.availability.reason}</span>}
                      {doctor.availability?.updated_at && <span>Last updated: {formatDate(doctor.availability.updated_at)}</span>}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
          <p className="nurse-directory-note">A displayed status is operational information, not proof of physical presence. Before assignment, the backend rechecks the approved speciality, current status and active duty schedule.</p>
        </section>

        <aside className="nurse-safety">
          <ShieldCheck size={21} />
          <div><strong>Clinical safety and escalation</strong><p>The triage evaluator remains in draft/shadow mode. Do not delay emergency escalation while locating a particular specialist. Disease diagnosis and final urgency classification require validated, clinically approved workflows.</p></div>
        </aside>
      </div>
    </DashboardLayout>
  );
}
