
import {
  useCallback,
  useEffect,
  useMemo,
  useState
} from "react";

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
  X
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";

import "./NurseDashboard.css";


function formatDate(value) {
  if (!value) return "Date unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Date unavailable";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });
}


function getPatientName(patient) {
  return (
    `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() ||
    "Patient name unavailable"
  );
}


function MetricCard({ icon: Icon, label, value, note, color }) {
  return (
    <article className={`nurse-metric-card ${color}`}>
      <span className="nurse-metric-icon">
        <Icon size={23} />
      </span>

      <div>
        <span>{label}</span>
        <strong>{value ?? "—"}</strong>
        <small>{note}</small>
      </div>
    </article>
  );
}


function QuickAction({
  icon: Icon,
  title,
  description,
  onClick
}) {
  return (
    <button
      type="button"
      className="nurse-action-card"
      onClick={onClick}
    >
      <span className="nurse-action-icon">
        <Icon size={22} />
      </span>

      <strong>{title}</strong>

      <p>{description}</p>

      <span className="nurse-action-link">
        Open module
        <ArrowRight size={15} />
      </span>
    </button>
  );
}


export default function NurseDashboard({
  staffName = "Nurse"
}) {
  const navigate = useNavigate();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const [overview, setOverview] = useState(null);
  const [recentVisits, setRecentVisits] = useState([]);
  const [doctors, setDoctors] = useState([]);

  const [doctorSearch, setDoctorSearch] = useState("");
  const [specialtyFilter, setSpecialtyFilter] = useState("all");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");


  const menuItems = [
    { name: "Overview", icon: Activity },
    {
      name: "Patients",
      icon: Users,
      path: "/registered-patients"
    },
    {
      name: "Create Visit",
      icon: CalendarDays,
      path: "/create-visit"
    },
    {
      name: "Symptom Assessment",
      icon: Stethoscope,
      path: "/symptom-assessment"
    },
    {
      name: "Assessment History",
      icon: ClipboardList,
      path: "/assessment-history"
    },
    {
      name: "Vital Signs",
      icon: HeartPulse,
      path: "/vital-signs"
    },
    {
      name: "Medical History",
      icon: FileText,
      path: "/medical-history"
    }
  ];


  // ------------------------------------------
  // LOAD LIVE DASHBOARD DATA
  // ------------------------------------------

  const loadDashboard = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await apiRequest(
        "/api/nurse/dashboard/overview",
        {
          accessToken: token
        }
      );

      setOverview(result.overview || null);
      setRecentVisits(result.recent_visits || []);
      setDoctors(result.doctors || []);

    } catch (err) {
      console.error("NURSE DASHBOARD ERROR:", err);

      setOverview(null);
      setRecentVisits([]);
      setDoctors([]);

      setError(
        err.message || "Unable to load the Nurse Dashboard."
      );

      if (err.status === 401) {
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
    let ignore = false;

    const initialLoad = async () => {
      if (!token) {
        navigate("/login", { replace: true });
        return;
      }

      try {
        const result = await apiRequest(
          "/api/nurse/dashboard/overview",
          { accessToken: token }
        );

        if (!ignore) {
          setOverview(result.overview || null);
          setRecentVisits(result.recent_visits || []);
          setDoctors(result.doctors || []);
          setError("");
          setLoading(false);
        }

      } catch (err) {
        if (ignore) {
          return;
        }

        console.error("NURSE DASHBOARD ERROR:", err);
        setOverview(null);
        setRecentVisits([]);
        setDoctors([]);
        setError(err.message || "Unable to load the Nurse Dashboard.");
        setLoading(false);

        if (err.status === 401) {
          sessionStorage.removeItem("intellitriage_access_token");
          sessionStorage.removeItem("intellitriage_refresh_token");
          sessionStorage.removeItem("intellitriage_staff");
          navigate("/login", { replace: true });
        }
      }
    };

    initialLoad();

    return () => {
      ignore = true;
    };
  }, [token, navigate]);


  // ------------------------------------------
  // SPECIALTY FILTER
  // ------------------------------------------

  const specialties = useMemo(() => {
    return [
      ...new Set(
        doctors
          .map(doctor => doctor.specialization)
          .filter(value => value && String(value).trim())
      )
    ].sort();
  }, [doctors]);


  const filteredDoctors = useMemo(() => {
    const query = doctorSearch.trim().toLowerCase();

    return doctors.filter(doctor => {
      const specialty =
        doctor.specialization || "Not specified";

      const matchesSpecialty =
        specialtyFilter === "all" ||
        specialty === specialtyFilter;

      const searchable = [
        doctor.full_name,
        doctor.staff_code,
        doctor.specialization,
        doctor.qualification
      ].join(" ").toLowerCase();

      return (
        matchesSpecialty &&
        searchable.includes(query)
      );
    });
  }, [doctors, doctorSearch, specialtyFilter]);


  // ------------------------------------------
  // RECENT VISIT NAVIGATION
  // ------------------------------------------

  const openVisitAssessment = (visit) => {
    if (!visit?.patient?.id || !visit?.id) {
      return;
    }

    navigate("/symptom-assessment", {
      state: {
        patient: visit.patient,
        visit_id: visit.id
      }
    });
  };


  // ------------------------------------------
  // QUICK ACTIONS
  // ------------------------------------------

  const quickActions = [
    {
      title: "Patient Records",
      description: "Find a registered patient and review registration details.",
      icon: Users,
      path: "/registered-patients"
    },
    {
      title: "Create Patient Visit",
      description: "Start a new visit for a registered patient.",
      icon: CalendarDays,
      path: "/create-visit"
    },
    {
      title: "Symptom Assessment",
      description: "Record patient-reported symptoms for a visit.",
      icon: Stethoscope,
      path: "/symptom-assessment"
    },
    {
      title: "Vital Signs",
      description: "Record available vital signs and AVPU observations.",
      icon: HeartPulse,
      path: "/vital-signs"
    },
    {
      title: "Medical History",
      description: "Record documented patient medical history.",
      icon: FileText,
      path: "/medical-history"
    },
    {
      title: "Assessment History",
      description: "Review recorded patient assessment history.",
      icon: ClipboardList,
      path: "/assessment-history"
    }
  ];


  return (
    <DashboardLayout
      role="Nurse"
      staffName={staffName}
      menuItems={menuItems}
    >
      <div className="nurse-home">

        {/* --------------------------------
            WELCOME HEADER
        -------------------------------- */}

        <header className="nurse-home-hero">

          <div>
            <span className="nurse-home-eyebrow">
              NURSING / PATIENT CARE WORKSPACE
            </span>

            <h1>Welcome back, {staffName}</h1>

            <p>
              Manage patient visits, record clinical information,
              review triage support and locate approved doctors.
            </p>
          </div>

          <button
            type="button"
            className="nurse-refresh-button"
            onClick={loadDashboard}
            disabled={loading}
          >
            <RefreshCw
              size={17}
              className={loading ? "nurse-spin" : ""}
            />

            Refresh dashboard
          </button>

        </header>


        {/* --------------------------------
            ERROR STATE
        -------------------------------- */}

        {error && (
          <div className="nurse-dashboard-error" role="alert">
            <ShieldAlert size={19} />

            <div>
              <strong>Dashboard information unavailable</strong>
              <p>{error}</p>
            </div>

            <button
              type="button"
              onClick={loadDashboard}
            >
              Retry
            </button>
          </div>
        )}


        {/* --------------------------------
            LIVE STATISTICS
        -------------------------------- */}

        <section className="nurse-metrics-grid">

          <MetricCard
            icon={Users}
            label="Registered Patients"
            value={
              loading
                ? "—"
                : overview?.total_patients ?? "—"
            }
            note="Patient registration records"
            color="teal"
          />

          <MetricCard
            icon={ClipboardList}
            label="Total Visits"
            value={
              loading
                ? "—"
                : overview?.total_visits ?? "—"
            }
            note="Recorded patient visits"
            color="blue"
          />

          <MetricCard
            icon={CalendarDays}
            label="Today's Visits"
            value={
              loading
                ? "—"
                : overview?.today_visits ?? "—"
            }
            note="Based on UTC visit timestamps"
            color="orange"
          />

          <MetricCard
            icon={Stethoscope}
            label="Approved Doctors"
            value={
              loading
                ? "—"
                : overview?.approved_doctors ?? "—"
            }
            note="Approved doctor profiles"
            color="purple"
          />

        </section>


        {/* --------------------------------
            QUICK ACTIONS
        -------------------------------- */}

        <section className="nurse-section">

          <div className="nurse-section-heading">
            <div>
              <span>WORKSPACE</span>
              <h2>Quick Actions</h2>
              <p>Open the nursing modules you use regularly.</p>
            </div>
          </div>

          <div className="nurse-quick-actions">
            {quickActions.map(item => (
              <QuickAction
                key={item.title}
                icon={item.icon}
                title={item.title}
                description={item.description}
                onClick={() => navigate(item.path)}
              />
            ))}
          </div>

        </section>


        {/* --------------------------------
            TRIAGE AND CLINICAL SUPPORT
        -------------------------------- */}

        <section className="nurse-section">

          <div className="nurse-section-heading">
            <div>
              <span>CLINICAL DECISION SUPPORT</span>
              <h2>Triage and Clinical Review</h2>
              <p>
                Current capabilities and their clinical approval status.
              </p>
            </div>
          </div>


          <div className="nurse-clinical-grid">

            {/* TRIAGE */}

            <article className="nurse-clinical-card triage">
              <div className="nurse-clinical-card-top">
                <span className="nurse-clinical-icon">
                  <Activity size={22} />
                </span>

                <span className="nurse-status-pill pending">
                  Draft / Shadow Mode
                </span>
              </div>

              <h3>Emergency Criteria Review</h3>

              <p>
                The current Adult IITT and reference-card evaluators
                can identify candidate criteria from validated
                clinical observations for professional review.
              </p>

              <div className="nurse-clinical-detail">
                <ShieldCheck size={17} />

                <span>
                  Final urgency classification is disabled.
                  Candidate findings are not an emergency diagnosis.
                </span>
              </div>

              <button
                type="button"
                onClick={() => navigate("/symptom-assessment")}
              >
                Open assessment workspace
                <ArrowRight size={15} />
              </button>
            </article>


            {/* DISEASE PREDICTION */}

            <article className="nurse-clinical-card disease">
              <div className="nurse-clinical-card-top">
                <span className="nurse-clinical-icon">
                  <HeartPulse size={22} />
                </span>

                <span className="nurse-status-pill unavailable">
                  Not Enabled
                </span>
              </div>

              <h3>Disease Prediction</h3>

              <p>
                An approved disease prediction model is not currently
                configured in the project. The system must not
                generate or display unvalidated diagnoses.
              </p>

              <div className="nurse-clinical-detail">
                <ShieldAlert size={17} />

                <span>
                  Possible conditions are not currently generated
                  by the shadow-mode Adult IITT evaluator.
                </span>
              </div>

              <button
                type="button"
                onClick={() => navigate("/assessment-history")}
              >
                Review assessment history
                <ArrowRight size={15} />
              </button>
            </article>


            {/* DOCTOR MAPPING */}

            <article className="nurse-clinical-card doctor">
              <div className="nurse-clinical-card-top">
                <span className="nurse-clinical-icon">
                  <Stethoscope size={22} />
                </span>

                <span className="nurse-status-pill available">
                  Directory Available
                </span>
              </div>

              <h3>Doctor Speciality Directory</h3>

              <p>
                Browse administrator-approved doctors by the
                specialisation stored in their staff profiles.
              </p>

              <div className="nurse-clinical-detail">
                <ShieldCheck size={17} />

                <span>
                  This directory does not automatically assign
                  a patient to a doctor or confirm doctor availability.
                </span>
              </div>

              <button
                type="button"
                onClick={() => {
                  document.getElementById("nurse-doctor-directory")
                    ?.scrollIntoView({
                      behavior: "smooth",
                      block: "start"
                    });
                }}
              >
                View approved doctors
                <ArrowRight size={15} />
              </button>
            </article>

          </div>

        </section>


        {/* --------------------------------
            RECENT VISITS
        -------------------------------- */}

        <section className="nurse-section">

          <div className="nurse-section-heading">
            <div>
              <span>PATIENT CARE</span>
              <h2>Recent Patient Visits</h2>
              <p>
                Recently created visits available in the system.
              </p>
            </div>

            <button
              type="button"
              className="nurse-view-all"
              onClick={() => navigate("/registered-patients")}
            >
              Patient records
              <ArrowRight size={15} />
            </button>
          </div>


          <div className="nurse-recent-visits">

            {loading ? (
              <div className="nurse-dashboard-empty">
                Loading recent visits...
              </div>
            ) : recentVisits.length === 0 ? (
              <div className="nurse-dashboard-empty">
                <ClipboardList size={27} />

                <strong>No recent visits</strong>

                <span>
                  Patient visits will appear here after they are created.
                </span>

                <button
                  type="button"
                  onClick={() => navigate("/create-visit")}
                >
                  Create a patient visit
                </button>
              </div>
            ) : (
              recentVisits.map(visit => (
                <article
                  className="nurse-visit-row"
                  key={visit.id}
                >
                  <div className="nurse-visit-avatar">
                    <UserRound size={21} />
                  </div>

                  <div className="nurse-visit-info">
                    <strong>
                      {getPatientName(visit.patient)}
                    </strong>

                    <span>
                      {visit.patient?.patient_code || "Patient code unavailable"}
                    </span>

                    <p>
                      {visit.chief_complaint || "No chief complaint recorded"}
                    </p>
                  </div>

                  <div className="nurse-visit-meta">
                    <span>{formatDate(visit.created_at)}</span>

                    <button
                      type="button"
                      onClick={() => openVisitAssessment(visit)}
                      disabled={!visit.patient?.id}
                    >
                      Assess patient
                      <ArrowRight size={14} />
                    </button>
                  </div>
                </article>
              ))
            )}

          </div>

        </section>


        {/* --------------------------------
            APPROVED DOCTOR DIRECTORY
        -------------------------------- */}

        <section
          className="nurse-section"
          id="nurse-doctor-directory"
        >

          <div className="nurse-section-heading">
            <div>
              <span>CLINICAL TEAM</span>
              <h2>Approved Doctor Directory</h2>
              <p>
                Doctors whose accounts have been approved
                by the administrator.
              </p>
            </div>

            <span className="nurse-doctor-count">
              {loading ? "—" : doctors.length} doctors
            </span>
          </div>


          <div className="nurse-doctor-filters">

            <label className="nurse-doctor-search">
              <Search size={18} />

              <input
                type="search"
                value={doctorSearch}
                onChange={event => setDoctorSearch(event.target.value)}
                placeholder="Search doctor or specialisation..."
                aria-label="Search doctors"
              />

              {doctorSearch && (
                <button
                  type="button"
                  onClick={() => setDoctorSearch("")}
                  aria-label="Clear doctor search"
                >
                  <X size={16} />
                </button>
              )}
            </label>


            <select
              value={specialtyFilter}
              onChange={event => setSpecialtyFilter(event.target.value)}
              aria-label="Filter doctors by specialisation"
            >
              <option value="all">All Specialisations</option>

              {specialties.map(specialty => (
                <option key={specialty} value={specialty}>
                  {specialty}
                </option>
              ))}
            </select>

          </div>


          {loading ? (
            <div className="nurse-dashboard-empty">
              Loading approved doctors...
            </div>
          ) : filteredDoctors.length === 0 ? (
            <div className="nurse-dashboard-empty">
              <Stethoscope size={27} />

              <strong>No matching approved doctors</strong>

              <span>
                Try another specialisation or search term.
              </span>
            </div>
          ) : (
            <div className="nurse-doctor-grid">

              {filteredDoctors.map(doctor => (
                <article
                  className="nurse-doctor-card"
                  key={doctor.user_id}
                >
                  <div className="nurse-doctor-card-heading">
                    <span className="nurse-doctor-avatar">
                      {(doctor.full_name || "D")
                        .charAt(0)
                        .toUpperCase()}
                    </span>

                    <span className="nurse-doctor-approved">
                      <CheckCircle2 size={14} />
                      Approved
                    </span>
                  </div>

                  <h3>{doctor.full_name || "Doctor"}</h3>

                  <p className="nurse-doctor-specialty">
                    {doctor.specialization || "Specialisation not recorded"}
                  </p>

                  <div className="nurse-doctor-detail">
                    <span>Staff Code</span>
                    <strong>
                      {doctor.staff_code || "Not assigned"}
                    </strong>
                  </div>

                  <div className="nurse-doctor-detail">
                    <span>Qualification</span>
                    <strong>
                      {doctor.qualification || "Not provided"}
                    </strong>
                  </div>
                </article>
              ))}

            </div>
          )}

        </section>


        {/* --------------------------------
            SAFETY NOTICE
        -------------------------------- */}

        <section className="nurse-safety-note">
          <ShieldCheck size={21} />

          <div>
            <strong>Clinical responsibility and patient safety</strong>

            <p>
              IntelliTriage supports clinical information collection
              and review. It does not replace emergency procedures,
              clinical judgement or decisions made by qualified
              healthcare professionals. Any concerning findings
              must be escalated according to the facility's approved
              clinical protocols.
            </p>
          </div>
        </section>

      </div>
    </DashboardLayout>
  );
}
