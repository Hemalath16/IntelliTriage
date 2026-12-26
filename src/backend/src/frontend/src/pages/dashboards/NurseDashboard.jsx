import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, AlertTriangle, ArrowRight, BrainCircuit, CalendarDays,
  CheckCircle2, Clock3, LayoutDashboard, LogOut, Menu, RefreshCw,
  Stethoscope, UserRound, Users, X,
} from "lucide-react";
import { apiRequest } from "../../services/api";
import { ShieldCheck } from "lucide-react";
import DashboardSectionProvider from "./DashboardSectionProvider";
import RegisteredPatients from "../RegisteredPatients";
import PatientRegistration from "../PatientRegistration";
import VisitCreation from "../VisitCreation";
import PatientSymptoms from "../PatientSymptoms";
import VitalSigns from "../VitalSigns";
import VisitMedicalHistory from "../VisitMedicalHistory";
import MedicalHistory from "../MedicalHistory";
import SymptomAssessment from "../SymptomAssessment";
import "./NurseDashboard_Complete.css";

const MENU = [
  { id: "overview", label: "Overview", icon: LayoutDashboard, target: "nurse-overview" },
  { id: "patients", label: "Registered Patients", icon: Users },
  { id: "register", label: "Register Patient", icon: UserRound },
  { id: "visits", label: "Create Visit", icon: CalendarDays },
  { id: "symptoms", label: "Symptom Assessment", icon: Activity },
  { id: "vitals", label: "Vital Signs", icon: Stethoscope },
  { id: "assessment", label: "Clinical Assessment", icon: ShieldCheck },
];

const getToken = () => sessionStorage.getItem("intellitriage_access_token") || "";
const fullName = (p = {}) => `${p.first_name || ""} ${p.last_name || ""}`.trim() || "Patient details unavailable";
const formatDate = (value) => {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Not recorded" : date.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
};
const candidateText = (output) => {
  if (!Array.isArray(output)) return output ? String(output) : "No candidate output stored";
  return output.map((item) => typeof item === "string" ? item : item?.condition || item?.disease || item?.name || item?.label || "Candidate").join(", ") || "No candidate output stored";
};

function Metric({ icon: Icon, label, value, helper, tone, onClick }) {
  return <button type="button" className={`nurse-complete-metric ${tone}`} onClick={onClick}>
    <span className="nurse-complete-metric-icon"><Icon size={21} /></span>
    <span className="nurse-complete-metric-copy"><span>{label}</span><strong>{value}</strong><small>{helper}</small></span>
    <ArrowRight size={17} className="nurse-complete-metric-arrow" />
  </button>;
}

function PanelHeading({ eyebrow, title, description, action }) {
  return <div className="nurse-complete-panel-heading"><div><span>{eyebrow}</span><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}</div>;
}

function EmptyState({ icon: Icon, title, detail }) {
  return <div className="nurse-complete-empty"><Icon size={25} /><strong>{title}</strong><span>{detail}</span></div>;
}

export default function NurseDashboard({ staffName = "Nurse" }) {
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState({});
  const [predictions, setPredictions] = useState([]);
  const [emergencyCases, setEmergencyCases] = useState([]);
  const [provisionalEmergencyCases, setProvisionalEmergencyCases] = useState([]);
  const [mappedDoctorDirectory, setMappedDoctorDirectory] = useState(null);
  const [errors, setErrors] = useState({});
  const [activeSection, setActiveSection] = useState("Overview");
  const [visitedSections, setVisitedSections] = useState(() => new Set(["Overview"]));
  const [workflowState, setWorkflowState] = useState(null);
  const selectNurseSection = useCallback((section, context = null) => {
    setActiveSection(section);
    setVisitedSections((previous) => new Set([...previous, section]));
    setWorkflowState(context);
  }, []);
  const navigateToSection = useCallback((path, options) => {
    const sectionByPath = {
      "/dashboard": "Overview",
      "/registered-patients": "Registered Patients",
      "/patient-registration": "Register Patient",
      "/create-visit": "Create Visit",
      "/patient-symptoms": "Symptom Assessment",
      "/vital-signs": "Vital Signs",
      "/visit-medical-history": "Medical History",
      "/medical-history": "Medical History Entry",
      "/symptom-assessment": "Clinical Assessment",
      "/nurse/clinical-review": "Clinical Assessment",
      "/ai-triage-results": "Prediction History",
    };
    if (sectionByPath[path]) selectNurseSection(sectionByPath[path], options?.state || null);
    else navigate(path, options);
  }, [navigate, selectNurseSection]);

  const firstName = useMemo(() => String(staffName || "Nurse").trim().split(/\s+/)[0] || "Nurse", [staffName]);
  const uniqueProvisionalEmergencyCases = useMemo(() => {
    const seenSessions = new Set();
    return provisionalEmergencyCases.filter((item) => {
      const stableId = item.assessment_session_id || item.id;
      if (!stableId) return true;
      const key = String(stableId);
      if (seenSessions.has(key)) return false;
      seenSessions.add(key);
      return true;
    });
  }, [provisionalEmergencyCases]);
  const todayLabel = new Date().toLocaleDateString("en-IN", { weekday: "long", day: "2-digit", month: "long", year: "numeric" });

  const loadDashboard = useCallback(async () => {
    const accessToken = getToken();
    if (!accessToken) { navigate("/login", { replace: true }); return; }
    setLoading(true);
    setErrors({});

    const [overviewResult, predictionResult, mappedDoctorResult] = await Promise.allSettled([
      apiRequest("/api/nurse/dashboard/overview", { accessToken }),
      apiRequest("/api/nurse/dashboard/ml-predictions", { accessToken }),
      apiRequest("/api/nurse/demo-routing/mapped-doctors", { accessToken }),
    ]);

    const nextErrors = {};
    if (overviewResult.status === "fulfilled") {
      setOverview(overviewResult.value?.overview || {});
      setEmergencyCases(Array.isArray(overviewResult.value?.emergency_cases) ? overviewResult.value.emergency_cases : []);
      setProvisionalEmergencyCases(Array.isArray(overviewResult.value?.provisional_emergency_cases) ? overviewResult.value.provisional_emergency_cases : []);
      if (overviewResult.value?.assessments_available === false) nextErrors.emergencies = overviewResult.value?.assessment_message || "Emergency records are unavailable.";
      if (overviewResult.value?.provisional_emergency_cases_available === false) nextErrors.provisionalEmergencies = overviewResult.value?.provisional_emergency_cases_message || "Provisional triage trace records are unavailable.";
    } else {
      nextErrors.overview = overviewResult.reason?.message || "Overview request failed.";
      setEmergencyCases([]);
      setProvisionalEmergencyCases([]);
      if ([401, 403].includes(overviewResult.reason?.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
        setLoading(false);
        return;
      }
    }

    if (predictionResult.status === "fulfilled") {
      setPredictions(Array.isArray(predictionResult.value?.predictions) ? predictionResult.value.predictions : []);
    } else {
      setPredictions([]);
      nextErrors.predictions = predictionResult.reason?.message || "Prediction history request failed.";
    }

    if (mappedDoctorResult.status === "fulfilled") {
      setMappedDoctorDirectory(mappedDoctorResult.value || { directory_status: "NO_ACTIVE_MAPPINGS", doctors: [] });
    } else {
      setMappedDoctorDirectory(null);
      nextErrors.doctors = mappedDoctorResult.reason?.message || "Academic demo mappings could not be loaded.";
    }
    setErrors(nextErrors);
    setLoading(false);
  }, [navigate]);

  useEffect(() => {
    const loadTimer = window.setTimeout(() => {
      void loadDashboard();
    }, 0);
    return () => window.clearTimeout(loadTimer);
  }, [loadDashboard]);

  const scrollTo = (id) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  const handleMenu = (item) => {
    setSidebarOpen(false);
    selectNurseSection(item.label);
    scrollTo(item.target || "nurse-overview");
  };
  const logout = async () => {
    const accessToken = getToken();
    try {
      if (accessToken) await apiRequest("/api/auth/logout", { method: "POST", accessToken, body: { refresh_token: sessionStorage.getItem("intellitriage_refresh_token") } });
    } catch (error) { console.error("Nurse logout request failed:", error); }
    finally {
      sessionStorage.removeItem("intellitriage_access_token");
      sessionStorage.removeItem("intellitriage_refresh_token");
      sessionStorage.removeItem("intellitriage_staff");
      navigate("/login", { replace: true });
    }
  };

  const patientCount = overview?.total_patients ?? "—";
  const visitCount = overview?.total_visits ?? "—";
  const predictionCount = predictions.length;
  const emergencyCount = overview?.emergency_cases ?? emergencyCases.length;

  const workspaceSections = new Set(["Registered Patients", "Register Patient", "Create Visit", "Symptom Assessment", "Vital Signs", "Medical History", "Medical History Entry", "Clinical Assessment"]);

  return <DashboardSectionProvider navigateToSection={navigateToSection} workflowState={workflowState}><div className="nurse-complete-shell">
    {sidebarOpen && <button type="button" className="nurse-complete-overlay" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
    <aside className={`nurse-complete-sidebar ${sidebarOpen ? "open" : ""}`}>
      <div className="nurse-complete-brand"><span><Activity size={22} /></span><div><strong>IntelliTriage</strong><small>NURSE WORKSPACE</small></div></div>
      <div className="nurse-complete-profile"><span className="nurse-complete-avatar">{firstName.charAt(0).toUpperCase()}</span><div><strong>{staffName}</strong><small>Approved nurse</small></div></div>
      <nav className="nurse-complete-nav" aria-label="Nurse dashboard sections">
        {MENU.map((item) => { const Icon = item.icon; return <button type="button" key={item.id} onClick={() => handleMenu(item)} className={activeSection === item.label ? "active" : ""} aria-current={activeSection === item.label ? "page" : undefined}><Icon size={18} /><span>{item.label}</span></button>; })}
      </nav>
      <div className="nurse-complete-sidebar-bottom"><div><CheckCircle2 size={16} />Shared patient workflow</div><button type="button" onClick={logout}><LogOut size={17} />Log out</button></div>
    </aside>

    <main className="nurse-complete-main" id="nurse-overview" hidden={workspaceSections.has(activeSection)}>
      <header className="nurse-complete-topbar">
        <button type="button" className="nurse-complete-menu-toggle" onClick={() => setSidebarOpen((value) => !value)} aria-label="Toggle navigation">{sidebarOpen ? <X size={21} /> : <Menu size={21} />}</button>
        <div><span>CLINICAL OPERATIONS</span><h1>{activeSection}</h1></div>
        <div className="nurse-complete-top-actions"><span><Clock3 size={15} />{todayLabel}</span><button type="button" onClick={loadDashboard} disabled={loading}><RefreshCw size={16} className={loading ? "spinning" : ""} />{loading ? "Refreshing" : "Refresh"}</button></div>
      </header>

      <div className="nurse-complete-content">
        <section className="nurse-complete-welcome">
          <div><span>INTELLITRIAGE / PATIENT CARE WORKSPACE</span><h2>Good day, {firstName}</h2><p>Choose one of the five work areas below. Patient visits are shared across authorised nurses to prevent duplicate encounters.</p></div>
          <button type="button" onClick={() => selectNurseSection("Create Visit")}><CalendarDays size={18} />Open visit workspace<ArrowRight size={17} /></button>
        </section>

        {errors.overview && <div className="nurse-complete-error"><AlertTriangle size={17} /><span>{errors.overview}</span><button type="button" onClick={loadDashboard}>Retry</button></div>}

        <section className="nurse-complete-modules" aria-label="Five nurse dashboard modules">
          <Metric icon={Users} label="Registered Patients" value={loading ? "—" : patientCount} helper="Search and open patient records" tone="teal" onClick={() => selectNurseSection("Registered Patients")} />
          <Metric icon={CalendarDays} label="Create Visit" value={loading ? "—" : visitCount} helper="Continue an open visit or create once" tone="blue" onClick={() => selectNurseSection("Create Visit")} />
          <Metric icon={BrainCircuit} label="Prediction History" value={loading ? "—" : predictionCount} helper="Saved research-only predictions" tone="purple" onClick={() => scrollTo("nurse-prediction-history")} />
          <Metric icon={AlertTriangle} label="Emergency Cases" value={loading ? "—" : emergencyCount} helper="Approved saved urgency classifications" tone="red" onClick={() => scrollTo("nurse-emergency-cases")} />
          <Metric icon={Stethoscope} label="Mapped Doctors" value={loading ? "—" : (mappedDoctorDirectory?.doctors || []).length} helper="Active academic mappings" tone="amber" onClick={() => scrollTo("nurse-mapped-doctors")} />
        </section>

        <section className="nurse-complete-section nurse-complete-workflow">
          <div className="nurse-complete-section-heading"><div><span>SHARED ENCOUNTER PROCESS</span><h2>One patient · One active visit · Shared across nurses</h2><p>A different nurse continues the same visit ID. A new encounter is created only when no active visit exists.</p></div><button type="button" onClick={() => selectNurseSection("Create Visit")}>Manage visits <ArrowRight size={15} /></button></div>
          <div className="nurse-complete-steps">{["Create or continue visit", "Record symptoms", "Record vital signs", "Review medical history", "Research prediction and doctor mapping"].map((item, index) => <div key={item}><span>{String(index + 1).padStart(2, "0")}</span><strong>{item}</strong>{index < 4 && <i />}</div>)}</div>
        </section>

        <div className="nurse-complete-two-col">
          <section className="nurse-complete-section" id="nurse-prediction-history">
            <PanelHeading eyebrow="MODEL RECORDS" title="Prediction History" description="Stored outputs linked to specific patients and visits." action={<button type="button" onClick={loadDashboard}>Refresh <RefreshCw size={14} /></button>} />
            {errors.predictions ? <EmptyState icon={AlertTriangle} title="Prediction history unavailable" detail={errors.predictions} /> : predictions.length === 0 ? <EmptyState icon={BrainCircuit} title="No saved predictions yet" detail="Predictions will appear after a nurse generates and saves one from the clinical review workflow." /> : <div className="nurse-complete-record-list">{predictions.slice(0, 5).map((item) => <article key={item.id}><span className="nurse-complete-record-icon"><BrainCircuit size={18} /></span><div><strong>{fullName(item.patient)}</strong><small>{item.patient?.patient_code || "Patient code unavailable"} · {item.visit?.chief_complaint || "Complaint not recorded"}</small><p>{candidateText(item.prediction_output)}</p><em>{formatDate(item.created_at)} · {item.mode || "RESEARCH_ONLY"}</em></div><button type="button" aria-label="Open prediction visit" onClick={() => selectNurseSection("Clinical Assessment", { patient: item.patient, visit_id: item.visit_id, visit: item.visit })}><ArrowRight size={16} /></button></article>)}</div>}
            <p className="nurse-complete-disclaimer">Research demonstration only. Candidate conditions and model scores are not diagnoses or calibrated probabilities.</p>
          </section>

          <section className="nurse-complete-section" id="nurse-emergency-cases">
            <div className="nurse-complete-emergency-heading">
              <div><span>CLINICAL ATTENTION</span><h2>Emergency Cases</h2></div>
              {uniqueProvisionalEmergencyCases.length > 0 && <b className="nurse-complete-emergency-count">{uniqueProvisionalEmergencyCases.length} pending</b>}
            </div>
            {uniqueProvisionalEmergencyCases.length > 0 && <p className="nurse-complete-emergency-disclaimer">Provisional RED findings — Not clinically approved.</p>}
            {errors.emergencies && <p className="nurse-complete-emergency-note" role="alert">Approved emergency records unavailable: {errors.emergencies}</p>}
            {errors.provisionalEmergencies && <p className="nurse-complete-emergency-note" role="alert">Provisional triage findings unavailable: {errors.provisionalEmergencies}</p>}
            {emergencyCases.length === 0 && uniqueProvisionalEmergencyCases.length === 0 && !errors.emergencies && !errors.provisionalEmergencies ? <p className="nurse-complete-emergency-empty">No approved or provisional findings.</p> : <div className="nurse-complete-emergency-rows">
              {emergencyCases.slice(0, 5).map((item) => {
                const assignment = item.assignments?.[0];
                return <article className="nurse-complete-emergency-row is-approved" key={`approved:${item.id}`}>
                  <span className="nurse-complete-emergency-kind">Approved emergency</span>
                  <div className="nurse-complete-emergency-patient"><strong>{fullName(item.patient)}</strong><small>Patient ID · {item.patient?.patient_code || item.patient_id || "Unavailable"}</small></div>
                  <div className="nurse-complete-emergency-date"><span>Assessment date</span><time>{formatDate(item.created_at)}</time></div>
                  <div className="nurse-complete-emergency-assignment"><span>Assignment</span><b>{assignment?.assignment_status || "Not assigned"}</b></div>
                  <button type="button" onClick={() => selectNurseSection("Clinical Assessment", { patient: item.patient, visit_id: item.visit_id, visit: item.visit, assessment_id: item.id, assessment_session_id: item.assessment_session_id })}>Review</button>
                </article>;
              })}
              {uniqueProvisionalEmergencyCases.map((item) => {
                const assessmentSessionId = item.assessment_session_id || item.id;
                const assignment = item.assignments?.[0];
                return <article className="nurse-complete-emergency-row is-provisional" key={`provisional:${assessmentSessionId || item.id}`}>
                  <span className="nurse-complete-emergency-kind">Provisional RED</span>
                  <div className="nurse-complete-emergency-patient"><strong>{fullName(item.patient)}</strong><small>Patient ID · {item.patient?.patient_code || item.patient_id || "Unavailable"}</small></div>
                  <div className="nurse-complete-emergency-date"><span>Assessment date</span><time>{formatDate(item.created_at)}</time></div>
                  <div className="nurse-complete-emergency-assignment"><span>Assignment</span><b>{assignment?.assignment_status || "Not assigned"}</b></div>
                  <button type="button" onClick={() => selectNurseSection("Clinical Assessment", { patient: item.patient, patient_id: item.patient_id, visit_id: item.visit_id, visit: item.visit, assessment_id: assessmentSessionId, assessment_session_id: assessmentSessionId })}>Review</button>
                </article>;
              })}
            </div>}
          </section>
        </div>

        <section className="nurse-complete-section" id="nurse-mapped-doctors">
          <PanelHeading eyebrow="ACADEMIC DEMO DIRECTORY" title="Mapped Doctors" description="Active academic demo mappings remain visible when a doctor is temporarily unavailable. Only approved doctors marked AVAILABLE with an active schedule are recommendation eligible." action={<button type="button" onClick={loadDashboard} disabled={loading}>Refresh <RefreshCw size={14} /></button>} />
          {errors.doctors ? <EmptyState icon={AlertTriangle} title="Academic mappings unavailable" detail={errors.doctors} /> : mappedDoctorDirectory?.directory_status === "NO_ACTIVE_MAPPINGS" ? <EmptyState icon={Stethoscope} title="No active academic demo mappings" detail="An administrator can configure academic demo disease mappings for approved doctors." /> : <>
            {(mappedDoctorDirectory?.unmatched_mappings || []).map((mapping) => <p className="nurse-complete-mapping-note" role="status" key={mapping.id}>{mapping.display_name || mapping.presentation_key} · {mapping.department}: {mapping.status_message}</p>)}
            {(mappedDoctorDirectory?.doctors || []).length === 0 ? <EmptyState icon={Stethoscope} title="Active mappings have no matching approved doctor" detail="The saved academic mappings are present, but none currently resolve to an approved doctor profile and matching registered specialty." /> : <div className="nurse-complete-doctor-grid">{mappedDoctorDirectory.doctors.map((doctor) => <article key={doctor.user_id}>
              <span><UserRound size={19} /></span><div><strong>{doctor.full_name || "Doctor"}</strong><small>{doctor.mapped_departments.join(", ") || "Department not recorded"} · {doctor.specialization || "Specialty not recorded"} · {doctor.staff_code || "Staff ID unavailable"}</small>
                <em>{doctor.mapped_diseases.join(", ")}</em><small>Approval: {doctor.approval_status}</small><small>Availability: {String(doctor.availability_status || "STATUS_NOT_RECORDED").replaceAll("_", " ")}</small><small>Schedule: {doctor.schedule_active_now ? "Active now" : Number(doctor.active_schedule_count || 0) > 0 ? "Not active at this time" : "No active schedule configured"}</small>
              </div><b className={doctor.eligibility_status === "MAPPED_AND_ELIGIBLE" ? "eligible" : "unavailable"}><i />{doctor.eligibility_status === "MAPPED_AND_ELIGIBLE" ? "Eligible now" : "Not eligible now"}</b>
            </article>)}</div>}
          </>}
        </section>

      </div>
    </main>
    {visitedSections.has("Registered Patients") && <section className="dashboard-content nurse-dashboard-section" hidden={activeSection !== "Registered Patients"}><RegisteredPatients embedded onSelectSection={selectNurseSection} /></section>}
    {visitedSections.has("Register Patient") && <section className="dashboard-content nurse-dashboard-section" hidden={activeSection !== "Register Patient"}><PatientRegistration embedded onSelectSection={selectNurseSection} /></section>}
    {visitedSections.has("Create Visit") && <section className="dashboard-content nurse-dashboard-section" hidden={activeSection !== "Create Visit"}><VisitCreation key={workflowState?.patient?.id || "visit-workspace"} /></section>}
    {visitedSections.has("Symptom Assessment") && <section className="dashboard-content nurse-dashboard-section" hidden={activeSection !== "Symptom Assessment"}><PatientSymptoms key={workflowState?.assessment_session_id || workflowState?.visit_id || "symptoms-workspace"} /></section>}
    {visitedSections.has("Vital Signs") && <section className="dashboard-content nurse-dashboard-section" hidden={activeSection !== "Vital Signs"}><VitalSigns key={workflowState?.assessment_session_id || workflowState?.visit_id || "vitals-workspace"} /></section>}
    {activeSection === "Medical History Entry" && <section className="dashboard-content nurse-dashboard-section"><MedicalHistory /></section>}
    {activeSection === "Medical History" && <section className="dashboard-content nurse-dashboard-section"><VisitMedicalHistory key={workflowState?.assessment_session_id || workflowState?.visit_id || "medical-history-workspace"} /></section>}
    {visitedSections.has("Clinical Assessment") && <section className="dashboard-content nurse-dashboard-section" hidden={activeSection !== "Clinical Assessment"}><SymptomAssessment embedded key={workflowState?.assessment_session_id || workflowState?.visit_id || "assessment-workspace"} /></section>}
  </div></DashboardSectionProvider>;
}
