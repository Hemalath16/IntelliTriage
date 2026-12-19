import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, AlertTriangle, ArrowRight, BrainCircuit, CalendarDays,
  CheckCircle2, Clock3, LayoutDashboard, LogOut, Menu, RefreshCw,
  Stethoscope, UserRound, Users, X,
} from "lucide-react";
import { apiRequest } from "../../services/api";
import "./NurseDashboard_Complete.css";

const MENU = [
  { id: "overview", label: "Overview", icon: LayoutDashboard, target: "nurse-overview" },
  { id: "patients", label: "Registered Patients", icon: Users, path: "/registered-patients" },
  { id: "visits", label: "Create Visit", icon: CalendarDays, path: "/create-visit" },
  { id: "predictions", label: "Prediction History", icon: BrainCircuit, target: "nurse-prediction-history" },
  { id: "emergencies", label: "Emergency Cases", icon: AlertTriangle, target: "nurse-emergency-cases" },
  { id: "doctors", label: "Mapped Doctors", icon: Stethoscope, target: "nurse-mapped-doctors" },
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
  const [availableDoctors, setAvailableDoctors] = useState([]);
  const [errors, setErrors] = useState({});

  const firstName = useMemo(() => String(staffName || "Nurse").trim().split(/\s+/)[0] || "Nurse", [staffName]);
  const todayLabel = new Date().toLocaleDateString("en-IN", { weekday: "long", day: "2-digit", month: "long", year: "numeric" });

  const loadDashboard = useCallback(async () => {
    const accessToken = getToken();
    if (!accessToken) { navigate("/login", { replace: true }); return; }
    setLoading(true);
    setErrors({});

    const [overviewResult, predictionResult, routeResult] = await Promise.allSettled([
      apiRequest("/api/nurse/dashboard/overview", { accessToken }),
      apiRequest("/api/nurse/dashboard/ml-predictions", { accessToken }),
      apiRequest("/api/nurse/clinical-routes", { accessToken }),
    ]);

    const nextErrors = {};
    if (overviewResult.status === "fulfilled") {
      setOverview(overviewResult.value?.overview || {});
      setEmergencyCases(Array.isArray(overviewResult.value?.emergency_cases) ? overviewResult.value.emergency_cases : []);
      if (overviewResult.value?.assessments_available === false) nextErrors.emergencies = overviewResult.value?.assessment_message || "Emergency records are unavailable.";
    } else {
      nextErrors.overview = overviewResult.reason?.message || "Overview request failed.";
      setEmergencyCases([]);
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

    if (routeResult.status === "fulfilled") {
      const routes = Array.isArray(routeResult.value?.routes) ? routeResult.value.routes : [];
      const recommendations = await Promise.allSettled(routes.slice(0, 15).map((route) => apiRequest("/api/nurse/doctor-recommendations", {
        method: "POST", accessToken, body: { presentation_key: route.presentation_key },
      })));
      const doctorMap = new Map();
      recommendations.forEach((result, index) => {
        if (result.status !== "fulfilled") return;
        const route = routes[index];
        (result.value?.available_doctors || []).forEach((doctor) => {
          const key = String(doctor.user_id || doctor.staff_code || doctor.full_name);
          if (!doctorMap.has(key)) doctorMap.set(key, { ...doctor, matchedSpeciality: route.speciality, matchedDepartment: route.department, presentation_key: route.presentation_key });
        });
      });
      setAvailableDoctors([...doctorMap.values()]);
      if (recommendations.some((item) => item.status === "rejected")) nextErrors.doctors = "Some approved speciality routes could not be checked for current doctor availability.";
    } else {
      setAvailableDoctors([]);
      nextErrors.doctors = routeResult.reason?.message || "Approved speciality routes could not be loaded.";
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
    if (item.path) { navigate(item.path); return; }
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

  return <div className="nurse-complete-shell">
    {sidebarOpen && <button type="button" className="nurse-complete-overlay" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
    <aside className={`nurse-complete-sidebar ${sidebarOpen ? "open" : ""}`}>
      <div className="nurse-complete-brand"><span><Activity size={22} /></span><div><strong>IntelliTriage</strong><small>NURSE WORKSPACE</small></div></div>
      <div className="nurse-complete-profile"><span className="nurse-complete-avatar">{firstName.charAt(0).toUpperCase()}</span><div><strong>{staffName}</strong><small>Approved nurse</small></div></div>
      <nav className="nurse-complete-nav" aria-label="Nurse dashboard sections">
        {MENU.map((item) => { const Icon = item.icon; return <button type="button" key={item.id} onClick={() => handleMenu(item)} className={item.id === "overview" ? "active" : ""}><Icon size={18} /><span>{item.label}</span>{item.id === "emergencies" && <b>{emergencyCount === "—" ? "" : emergencyCount}</b>}</button>; })}
      </nav>
      <div className="nurse-complete-sidebar-bottom"><div><CheckCircle2 size={16} />Shared patient workflow</div><button type="button" onClick={logout}><LogOut size={17} />Log out</button></div>
    </aside>

    <main className="nurse-complete-main" id="nurse-overview">
      <header className="nurse-complete-topbar">
        <button type="button" className="nurse-complete-menu-toggle" onClick={() => setSidebarOpen((value) => !value)} aria-label="Toggle navigation">{sidebarOpen ? <X size={21} /> : <Menu size={21} />}</button>
        <div><span>CLINICAL OPERATIONS</span><h1>Overview</h1></div>
        <div className="nurse-complete-top-actions"><span><Clock3 size={15} />{todayLabel}</span><button type="button" onClick={loadDashboard} disabled={loading}><RefreshCw size={16} className={loading ? "spinning" : ""} />{loading ? "Refreshing" : "Refresh"}</button></div>
      </header>

      <div className="nurse-complete-content">
        <section className="nurse-complete-welcome">
          <div><span>INTELLITRIAGE / PATIENT CARE WORKSPACE</span><h2>Good day, {firstName}</h2><p>Choose one of the five work areas below. Patient visits are shared across authorised nurses to prevent duplicate encounters.</p></div>
          <button type="button" onClick={() => navigate("/create-visit")}><CalendarDays size={18} />Open visit workspace<ArrowRight size={17} /></button>
        </section>

        {errors.overview && <div className="nurse-complete-error"><AlertTriangle size={17} /><span>{errors.overview}</span><button type="button" onClick={loadDashboard}>Retry</button></div>}

        <section className="nurse-complete-modules" aria-label="Five nurse dashboard modules">
          <Metric icon={Users} label="Registered Patients" value={loading ? "—" : patientCount} helper="Search and open patient records" tone="teal" onClick={() => navigate("/registered-patients")} />
          <Metric icon={CalendarDays} label="Create Visit" value={loading ? "—" : visitCount} helper="Continue an open visit or create once" tone="blue" onClick={() => navigate("/create-visit")} />
          <Metric icon={BrainCircuit} label="Prediction History" value={loading ? "—" : predictionCount} helper="Saved research-only predictions" tone="purple" onClick={() => scrollTo("nurse-prediction-history")} />
          <Metric icon={AlertTriangle} label="Emergency Cases" value={loading ? "—" : emergencyCount} helper="Approved saved urgency classifications" tone="red" onClick={() => scrollTo("nurse-emergency-cases")} />
          <Metric icon={Stethoscope} label="Mapped Doctors" value={loading ? "—" : availableDoctors.length} helper="Approved routes and available doctors" tone="amber" onClick={() => scrollTo("nurse-mapped-doctors")} />
        </section>

        <section className="nurse-complete-section nurse-complete-workflow">
          <div className="nurse-complete-section-heading"><div><span>SHARED ENCOUNTER PROCESS</span><h2>One patient · One active visit · Shared across nurses</h2><p>A different nurse continues the same visit ID. A new encounter is created only when no active visit exists.</p></div><button type="button" onClick={() => navigate("/create-visit")}>Manage visits <ArrowRight size={15} /></button></div>
          <div className="nurse-complete-steps">{["Create or continue visit", "Record symptoms", "Record vital signs", "Review medical history", "Research prediction and doctor mapping"].map((item, index) => <div key={item}><span>{String(index + 1).padStart(2, "0")}</span><strong>{item}</strong>{index < 4 && <i />}</div>)}</div>
        </section>

        <div className="nurse-complete-two-col">
          <section className="nurse-complete-section" id="nurse-prediction-history">
            <PanelHeading eyebrow="MODEL RECORDS" title="Prediction History" description="Stored outputs linked to specific patients and visits." action={<button type="button" onClick={loadDashboard}>Refresh <RefreshCw size={14} /></button>} />
            {errors.predictions ? <EmptyState icon={AlertTriangle} title="Prediction history unavailable" detail={errors.predictions} /> : predictions.length === 0 ? <EmptyState icon={BrainCircuit} title="No saved predictions yet" detail="Predictions will appear after a nurse generates and saves one from the clinical review workflow." /> : <div className="nurse-complete-record-list">{predictions.slice(0, 5).map((item) => <article key={item.id}><span className="nurse-complete-record-icon"><BrainCircuit size={18} /></span><div><strong>{fullName(item.patient)}</strong><small>{item.patient?.patient_code || "Patient code unavailable"} · {item.visit?.chief_complaint || "Complaint not recorded"}</small><p>{candidateText(item.prediction_output)}</p><em>{formatDate(item.created_at)} · {item.mode || "RESEARCH_ONLY"}</em></div><button type="button" aria-label="Open prediction visit" onClick={() => navigate("/nurse/clinical-review", { state: { patient: item.patient, visit_id: item.visit_id, visit: item.visit } })}><ArrowRight size={16} /></button></article>)}</div>}
            <p className="nurse-complete-disclaimer">Research demonstration only. Candidate conditions and model scores are not diagnoses or calibrated probabilities.</p>
          </section>

          <section className="nurse-complete-section" id="nurse-emergency-cases">
            <PanelHeading eyebrow="CLINICAL ATTENTION" title="Emergency Cases" description="Only verified, approved triage classifications appear here." />
            {overview?.clinical_classification_status === "PENDING_CLINICAL_APPROVAL" && (
              <p className="nurse-complete-disclaimer" role="note">
                Automated triage classification is pending clinical approval. Historical urgency values without approval evidence are not shown as final emergency cases.
              </p>
            )}
            {errors.emergencies ? <EmptyState icon={AlertTriangle} title="Emergency records unavailable" detail={errors.emergencies} /> : emergencyCases.length === 0 ? <EmptyState icon={CheckCircle2} title="No approved Emergency classifications" detail="Unapproved or historical urgency values are withheld. This panel is not a live emergency alerting system." /> : <div className="nurse-complete-emergency-list">{emergencyCases.slice(0, 5).map((item) => <article key={item.id}><span><AlertTriangle size={17} /></span><div><strong>{fullName(item.patient)}</strong><small>{item.visit?.chief_complaint || "Complaint not recorded"}</small><em>{formatDate(item.created_at)}</em></div><button type="button" onClick={() => navigate("/nurse/clinical-review", { state: { patient: item.patient, visit_id: item.visit_id, visit: item.visit, assessment_id: item.id } })}>Review</button></article>)}</div>}
            <p className="nurse-complete-emergency-note">A suspected emergency requires immediate care under facility protocol. Do not wait for dashboard updates.</p>
          </section>
        </div>

        <section className="nurse-complete-section" id="nurse-mapped-doctors">
          <PanelHeading eyebrow="REFERRAL DIRECTORY" title="Mapped Doctors" description="Only approved speciality mappings and currently available doctors with active schedules are shown." action={<button type="button" onClick={() => navigate("/nurse/clinical-review")}>Open doctor routing <ArrowRight size={14} /></button>} />
          {errors.doctors ? <EmptyState icon={AlertTriangle} title="Doctor availability unavailable" detail={errors.doctors} /> : availableDoctors.length === 0 ? <EmptyState icon={Stethoscope} title="No currently available mapped doctors" detail="Verify approved speciality mappings and doctors' current availability and duty schedules." /> : <div className="nurse-complete-doctor-grid">{availableDoctors.slice(0, 8).map((doctor, index) => <article key={doctor.user_id || doctor.staff_code || index}><span><UserRound size={19} /></span><div><strong>Dr. {doctor.full_name || "Doctor"}</strong><small>{doctor.specialization || doctor.matchedSpeciality || "Approved speciality"}</small><em>{doctor.matchedDepartment || "Approved department"}</em></div><b><i />Available</b></article>)}</div>}
        </section>

        <footer className="nurse-complete-footer"><ShieldIcon /><span>IntelliTriage supports clinical decision-making and does not replace professional medical judgement. All research predictions must be interpreted by qualified clinicians.</span></footer>
      </div>
    </main>
  </div>;
}

function ShieldIcon() { return <span><CheckCircle2 size={18} /></span>; }
