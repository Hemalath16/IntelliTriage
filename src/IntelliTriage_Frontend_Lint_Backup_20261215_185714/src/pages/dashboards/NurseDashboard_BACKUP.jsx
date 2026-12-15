import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Clock3,
  FileText,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { apiRequest } from "../../services/api";
import "./NurseDashboard.css";

const NAV_ITEMS = [
  { label: "Overview", icon: LayoutDashboard, path: "/dashboard" },
  { label: "Registered patients", icon: Users, path: "/registered-patients" },
  { label: "Create visit", icon: CalendarDays, path: "/create-visit" },
  { label: "Medical history", icon: FileText, path: "/medical-history" },
  { label: "Assessment history", icon: ClipboardList, path: "/assessment-history" },
];

const getToken = () => sessionStorage.getItem("intellitriage_access_token") || "";

function getPatientName(patient = {}) {
  return `${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient details unavailable";
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not recorded";
  return date.toLocaleString("en-IN", {
    day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

function getCandidates(output) {
  if (!Array.isArray(output)) return [];
  return output.map((item) => {
    if (typeof item === "string") return item;
    return item?.condition || item?.name || item?.label || item?.disease || "Candidate";
  }).filter(Boolean).slice(0, 3);
}

function Metric({ icon: Icon, label, value, caption, tone }) {
  return (
    <article className={`nurse-command-metric ${tone || "teal"}`}>
      <span className="nurse-command-metric-icon"><Icon size={21} /></span>
      <div><span>{label}</span><strong>{value}</strong><small>{caption}</small></div>
    </article>
  );
}

function EmptyState({ icon: Icon, title, message, action, onAction }) {
  return (
    <div className="nurse-command-empty">
      <span><Icon size={23} /></span>
      <strong>{title}</strong>
      <p>{message}</p>
      {action && <button type="button" onClick={onAction}>{action}<ArrowRight size={15} /></button>}
    </div>
  );
}

export default function NurseDashboard({ staffName = "Nurse" }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [overview, setOverview] = useState(null);
  const [predictions, setPredictions] = useState([]);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [predictionsLoading, setPredictionsLoading] = useState(true);
  const [overviewError, setOverviewError] = useState("");
  const [predictionsError, setPredictionsError] = useState("");
  const [search, setSearch] = useState("");

  const logout = async () => {
    const token = getToken();
    try {
      if (token) {
        await apiRequest("/api/auth/logout", {
          method: "POST",
          accessToken: token,
          body: { refresh_token: sessionStorage.getItem("intellitriage_refresh_token") },
        });
      }
    } catch (error) {
      console.warn("Logout request did not complete:", error?.message || error);
    } finally {
      sessionStorage.removeItem("intellitriage_access_token");
      sessionStorage.removeItem("intellitriage_refresh_token");
      sessionStorage.removeItem("intellitriage_staff");
      navigate("/login", { replace: true });
    }
  };

  const loadDashboard = useCallback(async () => {
    const token = getToken();
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setOverviewLoading(true);
    setPredictionsLoading(true);
    setOverviewError("");
    setPredictionsError("");

    const [overviewResult, predictionResult] = await Promise.allSettled([
      apiRequest("/api/nurse/dashboard/overview", { accessToken: token }),
      apiRequest("/api/nurse/dashboard/ml-predictions", { accessToken: token }),
    ]);

    if (overviewResult.status === "fulfilled") {
      setOverview(overviewResult.value || {});
    } else {
      const error = overviewResult.reason;
      setOverviewError(error?.message || "Unable to load dashboard overview.");
      if ([401, 403].includes(error?.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    }

    if (predictionResult.status === "fulfilled") {
      const data = predictionResult.value || {};
      setPredictions(Array.isArray(data.predictions) ? data.predictions : []);
    } else {
      const error = predictionResult.reason;
      setPredictionsError(error?.message || "Research prediction history is unavailable.");
      setPredictions([]);
      if ([401, 403].includes(error?.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    }

    setOverviewLoading(false);
    setPredictionsLoading(false);
  }, [navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadDashboard();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadDashboard]);

  useEffect(() => {
    const timerId = window.setTimeout(() => setSidebarOpen(false), 0);
    return () => window.clearTimeout(timerId);
  }, [location.pathname]);

  const data = overview || {};
  const counts = data.overview || {};
  const visits = Array.isArray(data.recent_visits) ? data.recent_visits : [];
  const emergencies = Array.isArray(data.emergency_cases) ? data.emergency_cases : [];
  const filteredVisits = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return visits;
    return visits.filter((visit) => {
      const patient = visit.patient || {};
      return [getPatientName(patient), patient.patient_code, visit.chief_complaint, visit.visit_type, visit.id]
        .some((value) => String(value || "").toLowerCase().includes(term));
    });
  }, [visits, search]);

  const openVisit = (visit, stage = "review") => {
    const patient = visit?.patient || {};
    if (!visit?.id || !patient?.id) {
      setOverviewError("Patient details are missing for this visit. Open Registered patients and select the visit again.");
      return;
    }
    const state = { patient, visit_id: visit.id, visit };
    if (stage === "symptoms") navigate("/symptom-assessment", { state });
    else if (stage === "vitals") navigate("/vital-signs", { state });
    else navigate("/nurse/clinical-review", { state });
  };

  const openPrediction = (row) => {
    const patient = { id: row.patient_id, ...(row.patient || {}) };
    navigate("/nurse/clinical-review", {
      state: { patient, visit_id: row.visit_id, visit: row.visit || { id: row.visit_id, patient_id: row.patient_id } },
    });
  };

  const firstName = String(staffName || "Nurse").trim().split(/\s+/)[0] || "Nurse";
  const activeLabel = NAV_ITEMS.find((item) => item.path === location.pathname)?.label || "Overview";

  return (
    <div className="nurse-command-shell">
      <aside className={`nurse-command-sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="nurse-command-brand">
          <span className="nurse-command-brand-mark"><Activity size={23} /></span>
          <div><strong>IntelliTriage</strong><small>SMARTER TRIAGE. BETTER CARE.</small></div>
        </div>

        <div className="nurse-command-profile">
          <span className="nurse-command-avatar">{firstName.charAt(0).toUpperCase()}</span>
          <div><strong>{staffName}</strong><small>Nursing workspace</small></div>
          <span className="nurse-command-online" title="Signed in" />
        </div>

        <nav className="nurse-command-nav" aria-label="Nurse navigation">
          <span className="nurse-command-nav-caption">WORKSPACE</span>
          {NAV_ITEMS.map(({ label, icon: Icon, path }) => (
            <button key={path} type="button" className={location.pathname === path ? "active" : ""}
              onClick={() => navigate(path)} aria-current={location.pathname === path ? "page" : undefined}>
              <Icon size={18} /><span>{label}</span>{location.pathname === path && <i />}
            </button>
          ))}
          <span className="nurse-command-nav-caption secondary">PATIENT CARE</span>
          <button type="button" onClick={() => navigate("/registered-patients")}><HeartPulse size={18}/><span>Symptoms & vital signs</span></button>
          <button type="button" onClick={() => navigate("/assessment-history")}><BrainCircuit size={18}/><span>Prediction records</span></button>
        </nav>

        <div className="nurse-command-sidebar-bottom">
          <div className="nurse-command-sidebar-note"><ShieldCheck size={17}/><span>Clinical decision support. Clinician judgement remains essential.</span></div>
          <button type="button" className="nurse-command-logout" onClick={logout}><LogOut size={18}/><span>Logout</span></button>
        </div>
      </aside>

      {sidebarOpen && <button className="nurse-command-overlay" type="button" aria-label="Close menu" onClick={() => setSidebarOpen(false)} />}

      <main className="nurse-command-main">
        <header className="nurse-command-topbar">
          <button className="nurse-command-mobile-menu" type="button" onClick={() => setSidebarOpen((value) => !value)} aria-label="Toggle navigation">{sidebarOpen ? <X size={20}/> : <Menu size={20}/>}</button>
          <div><span className="nurse-command-crumb">NURSE / WORKSPACE</span><h2>{activeLabel}</h2></div>
          <div className="nurse-command-top-actions">
            <span className="nurse-command-date"><Clock3 size={15}/> {new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}</span>
            <button type="button" onClick={loadDashboard} disabled={overviewLoading || predictionsLoading} title="Refresh dashboard"><RefreshCw size={17} className={overviewLoading || predictionsLoading ? "spin" : ""}/></button>
          </div>
        </header>

        <div className="nurse-command-content">
          <section className="nurse-command-hero">
            <div><span className="nurse-command-eyebrow">PATIENT CARE OVERVIEW</span><h1>Good day, {firstName}</h1><p>Manage each patient visit from registration through symptom recording, vital signs, clinical review and doctor routing.</p>
              <div className="nurse-command-hero-pills"><span><CheckCircle2 size={14}/> Visit-centred records</span><span><ShieldCheck size={14}/> Secure staff access</span></div>
            </div>
            <div className="nurse-command-hero-actions">
              <button type="button" className="primary" onClick={() => navigate("/create-visit")}><CalendarDays size={17}/> Create patient visit</button>
              <button type="button" className="secondary" onClick={() => navigate("/registered-patients")}><Users size={17}/> Find patient</button>
            </div>
            <div className="nurse-command-hero-decoration"><HeartPulse size={56}/></div>
          </section>

          {overviewError && <div className="nurse-command-alert error" role="alert"><AlertTriangle size={17}/><span>{overviewError}</span><button type="button" onClick={loadDashboard}>Retry</button></div>}

          <section className="nurse-command-metrics">
            <Metric icon={Users} label="Registered patients" value={overviewLoading && !overview ? "—" : (counts.total_patients ?? 0)} caption="Patient records" tone="teal"/>
            <Metric icon={CalendarDays} label="Total visits" value={overviewLoading && !overview ? "—" : (counts.total_visits ?? 0)} caption="Created visits" tone="blue"/>
            <Metric icon={Clock3} label="Today's visits" value={overviewLoading && !overview ? "—" : (counts.today_visits ?? 0)} caption="Asia / Kolkata" tone="amber"/>
            <Metric icon={BrainCircuit} label="Research predictions" value={predictionsLoading ? "—" : predictions.length} caption="Saved model outputs" tone="violet"/>
          </section>

          <section className="nurse-command-section-heading">
            <div><span>THE NURSING WORKFLOW</span><h2>One patient. One visit. Every step connected.</h2><p>Use the same visit record for symptoms, vital signs, prediction and doctor referral.</p></div>
          </section>

          <section className="nurse-command-workflow">
            <article><span className="number">01</span><div className="icon teal"><Users size={20}/></div><div><strong>Patient</strong><small>Find or register patient</small></div><button type="button" onClick={() => navigate("/registered-patients")}>Open patients <ArrowRight size={14}/></button></article>
            <article><span className="number">02</span><div className="icon blue"><CalendarDays size={20}/></div><div><strong>Visit</strong><small>Record chief complaint</small></div><button type="button" onClick={() => navigate("/create-visit")}>Create visit <ArrowRight size={14}/></button></article>
            <article><span className="number">03</span><div className="icon amber"><HeartPulse size={20}/></div><div><strong>Symptoms & vitals</strong><small>Save clinical information</small></div><button type="button" onClick={() => navigate("/registered-patients")}>Select visit <ArrowRight size={14}/></button></article>
            <article><span className="number">04</span><div className="icon violet"><BrainCircuit size={20}/></div><div><strong>Review & route</strong><small>Prediction and available doctor</small></div><button type="button" onClick={() => navigate("/nurse/clinical-review")}>Open review <ArrowRight size={14}/></button></article>
          </section>

          <section className="nurse-command-quick-actions">
            <button type="button" onClick={() => navigate("/registered-patients")}><span className="teal"><Users size={20}/></span><div><strong>Registered patients</strong><small>Search and open patient records</small></div><ArrowRight size={17}/></button>
            <button type="button" onClick={() => navigate("/create-visit")}><span className="blue"><CalendarDays size={20}/></span><div><strong>Create a visit</strong><small>Start a new patient visit</small></div><ArrowRight size={17}/></button>
            <button type="button" onClick={() => navigate("/medical-history")}><span className="amber"><FileText size={20}/></span><div><strong>Medical history</strong><small>Review patient background</small></div><ArrowRight size={17}/></button>
            <button type="button" onClick={() => navigate("/assessment-history")}><span className="violet"><ClipboardList size={20}/></span><div><strong>Assessment history</strong><small>Review saved records</small></div><ArrowRight size={17}/></button>
          </section>

          <section className="nurse-command-panel">
            <div className="nurse-command-panel-head"><div><span>ACTIVE PATIENT WORK</span><h2>Recent visits</h2><p>Continue the same visit from symptom recording to doctor routing.</p></div><label className="nurse-command-search"><Search size={16}/><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search patient, code or complaint"/></label></div>
            {overviewLoading && !overview ? <div className="nurse-command-empty"><RefreshCw className="spin"/><strong>Loading patient visits…</strong></div> : filteredVisits.length === 0 ? <EmptyState icon={CalendarDays} title={search ? "No matching visits" : "No recent visits yet"} message={search ? "Try a different search term." : "Create a visit for a registered patient to begin the nursing workflow."} action={!search ? "Create first visit" : undefined} onAction={() => navigate("/create-visit")}/> : (
              <div className="nurse-command-visits">
                {filteredVisits.slice(0, 10).map((visit) => (
                  <article className="nurse-command-visit" key={visit.id}>
                    <span className="nurse-command-patient-avatar">{getPatientName(visit.patient).charAt(0).toUpperCase()}</span>
                    <div className="nurse-command-visit-info"><div><strong>{getPatientName(visit.patient)}</strong><span>{visit.patient?.patient_code || "No patient code"}</span></div><p>{visit.chief_complaint || "Chief complaint not recorded"}</p><small><Clock3 size={13}/> {formatDate(visit.created_at)} · {visit.visit_type || "Visit"}</small></div>
                    <div className="nurse-command-visit-actions"><button type="button" onClick={() => openVisit(visit, "symptoms")}>Symptoms</button><button type="button" onClick={() => openVisit(visit, "vitals")}>Vitals</button><button type="button" className="review" onClick={() => openVisit(visit, "review")}>Clinical review <ArrowRight size={14}/></button></div>
                  </article>
                ))}
              </div>
            )}
          </section>

          <section className="nurse-command-lower-grid">
            <div className="nurse-command-panel">
              <div className="nurse-command-panel-head compact"><div><span>RESEARCH MODE</span><h2>Saved disease predictions</h2><p>Research-only outputs linked to patient visits.</p></div><span className="nurse-command-count">{predictions.length}</span></div>
              <div className="nurse-command-research-note"><AlertTriangle size={16}/><p>These model candidates are not diagnoses. Scores are not calibrated probabilities and must not determine treatment or urgency.</p></div>
              {predictionsError ? <div className="nurse-command-inline-error" role="alert">{predictionsError}</div> : predictionsLoading ? <div className="nurse-command-empty"><RefreshCw className="spin"/>Loading predictions…</div> : predictions.length === 0 ? <EmptyState icon={BrainCircuit} title="No saved predictions" message="Open a visit's Clinical Review after symptom records have been saved to generate a research prediction."/> : (
                <div className="nurse-command-predictions">{predictions.slice(0, 6).map((row) => (
                  <article key={row.id}><span className="nurse-command-prediction-icon"><BrainCircuit size={18}/></span><div><strong>{getPatientName(row.patient)}</strong><small>{row.patient?.patient_code || "No patient code"} · {formatDate(row.created_at)}</small><p>{getCandidates(row.prediction_output).join(" · ") || "No candidates returned"}</p><em>{row.mode || "RESEARCH_ONLY"}</em></div><button type="button" onClick={() => openPrediction(row)}>Open visit <ArrowRight size={14}/></button></article>
                ))}</div>
              )}
            </div>

            <div className="nurse-command-panel nurse-command-emergencies"><div className="nurse-command-panel-head compact"><div><span>CLINICAL ATTENTION</span><h2>Saved emergency assessments</h2><p>Existing assessment records marked Emergency.</p></div><span className="nurse-command-emergency-count">{emergencies.length}</span></div>
              {!data.assessments_available ? <div className="nurse-command-inline-error">{data.assessment_message || "Emergency assessment records are unavailable."}</div> : emergencies.length === 0 ? <EmptyState icon={ShieldCheck} title="No saved emergency assessments" message="This list is based only on saved assessment records. Do not delay clinical escalation while waiting for dashboard data."/> : <div className="nurse-command-emergency-list">{emergencies.slice(0, 6).map((item) => <article key={item.id}><span><AlertTriangle size={17}/></span><div><strong>{getPatientName(item.patient)}</strong><small>{item.visit?.chief_complaint || "Complaint not recorded"} · {formatDate(item.created_at)}</small></div><button type="button" onClick={() => openVisit({ id: item.visit_id, patient: item.patient, chief_complaint: item.visit?.chief_complaint }, "review")}>Review <ArrowRight size={13}/></button></article>)}</div>}
              <p className="nurse-command-disclaimer">A suspected emergency requires immediate care under facility protocol; do not wait for a dashboard alert.</p>
            </div>
          </section>

          <section className="nurse-command-footer-note"><ShieldCheck size={18}/><p>IntelliTriage supports clinical decision-making and does not replace qualified clinical judgement. Disease predictions remain research-only and are separate from triage urgency decisions.</p></section>
        </div>
      </main>
    </div>
  );
}
