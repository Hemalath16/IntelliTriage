import { useCallback, useEffect, useMemo, useState } from "react";
import { useDashboardNavigate } from "./DashboardSectionContext";
import {
  Activity,
  ArrowRight,
  CalendarClock,
  Clock3,
  RefreshCw,
  Users,
  UserRound,
  ClipboardList,
} from "lucide-react";
import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./DoctorPatients.css";

const MENU_ITEMS = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "My Patients", icon: Users, path: "/doctor/patients" },
  { name: "My Availability", icon: CalendarClock, path: "/doctor/availability" },
];

function readStaff() {
  try {
    return JSON.parse(sessionStorage.getItem("intellitriage_staff") || "{}");
  } catch {
    return {};
  }
}

function getPatientName(patient = {}) {
  return `${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient name unavailable";
}

function getDate(value) {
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

function normalizeAssignment(item = {}) {
  return {
    ...item,
    id: item.id || item.assignment_id || item.doctor_assignment_id || "",
    assignment_status: String(item.assignment_status || item.status || "UNKNOWN").toUpperCase(),
  };
}

function getReviewableAssignment(assignments = []) {
  const reviewable = assignments.filter((item) =>
    ["ACCEPTED", "REQUESTED"].includes(item.assignment_status) && item.id
  );
  reviewable.sort((a, b) => {
    const aAccepted = a.assignment_status === "ACCEPTED" ? 1 : 0;
    const bAccepted = b.assignment_status === "ACCEPTED" ? 1 : 0;
    if (aAccepted !== bAccepted) return bAccepted - aAccepted;
    return new Date(b.created_at || b.assigned_at || 0) - new Date(a.created_at || a.assigned_at || 0);
  });
  return reviewable[0] || null;
}

export default function DoctorPatients({ embedded = false }) {
  const navigate = useDashboardNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const staff = readStaff();
  const staffName = staff.full_name || staff.name || staff.staff_name || "Doctor";

  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAssignments = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");
    try {
      const response = await apiRequest("/api/doctor/assignments/me", {
        method: "GET",
        accessToken: token,
      });
      const rows = Array.isArray(response?.assignments) ? response.assignments : [];
      setAssignments(rows.map(normalizeAssignment).filter((item) => item.id));
    } catch (err) {
      console.error("DOCTOR PATIENT LIST ERROR:", err);
      setAssignments([]);
      if ([401, 403].includes(err.status)) {
        setError(err.message || "You are not authorized to view these doctor assignments.");
        if (err.status === 401) {
          sessionStorage.removeItem("intellitriage_access_token");
          sessionStorage.removeItem("intellitriage_refresh_token");
          sessionStorage.removeItem("intellitriage_staff");
          navigate("/login", { replace: true });
        }
      } else {
        setError(err.message || "Unable to load your assigned patients.");
      }
    } finally {
      setLoading(false);
    }
  }, [token, navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadAssignments();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadAssignments]);

  const patientGroups = useMemo(() => {
    const groups = new Map();
    assignments.forEach((assignment) => {
      const patient = assignment.patient || {};
      const patientId = String(assignment.patient_id || patient.id || "");
      if (!patientId) return;
      if (!groups.has(patientId)) {
        groups.set(patientId, {
          patientId,
          patient,
          assignments: [],
        });
      }
      const group = groups.get(patientId);
      if ((!group.patient || Object.keys(group.patient).length === 0) && Object.keys(patient).length) {
        group.patient = patient;
      }
      group.assignments.push(assignment);
    });

    return Array.from(groups.values()).map((group) => ({
      ...group,
      assignments: group.assignments.sort((a, b) =>
        new Date(b.created_at || b.assigned_at || 0) - new Date(a.created_at || a.assigned_at || 0)
      ),
      reviewAssignment: getReviewableAssignment(group.assignments),
    })).sort((a, b) => getPatientName(a.patient).localeCompare(getPatientName(b.patient)));
  }, [assignments]);

  const openReview = (assignment) => {
    if (!assignment?.id || !["REQUESTED", "ACCEPTED"].includes(assignment.assignment_status)) return;
    navigate(`/doctor/assignments/${encodeURIComponent(assignment.id)}/review`, {
      state: { assignment },
    });
  };

  const pendingCount = assignments.filter((item) => item.assignment_status === "REQUESTED").length;
  const acceptedCount = assignments.filter((item) => item.assignment_status === "ACCEPTED").length;

  return (
    <DashboardLayout embedded={embedded} role="Doctor" staffName={staffName} menuItems={MENU_ITEMS}>
      <main className="doctor-patients-page">
        <header className="doctor-patients-header">
          <div>
            <span className="doctor-patients-eyebrow">DOCTOR WORKSPACE</span>
            <h1>My Patients</h1>
            <p>Patients linked to assignments for your authenticated doctor account.</p>
          </div>
          <button type="button" onClick={loadAssignments} disabled={loading} className="doctor-patients-refresh">
            <RefreshCw size={16} className={loading ? "doctor-patients-spin" : ""} />
            {loading ? "Refreshing…" : "Refresh"}
          </button>
        </header>

        <section className="doctor-patients-stats" aria-label="Assignment summary">
          <article><Users size={21}/><div><span>Mapped patients</span><strong>{loading ? "—" : patientGroups.length}</strong></div></article>
          <article><Clock3 size={21}/><div><span>Pending requests</span><strong>{loading ? "—" : pendingCount}</strong></div></article>
          <article><ClipboardList size={21}/><div><span>Accepted visits</span><strong>{loading ? "—" : acceptedCount}</strong></div></article>
        </section>

        {error && <div className="doctor-patients-alert" role="alert">{error}</div>}

        <section className="doctor-patients-list-section">
          <div className="doctor-patients-section-heading">
            <div><span>ASSIGNED PATIENT DIRECTORY</span><h2>Patient records</h2></div>
            <strong>{loading ? "—" : patientGroups.length}</strong>
          </div>

          {loading ? (
            <div className="doctor-patients-state"><RefreshCw className="doctor-patients-spin" size={24}/><strong>Loading assigned patients…</strong></div>
          ) : patientGroups.length === 0 ? (
            <div className="doctor-patients-state">
              <UserRound size={30}/>
              <strong>No patient assignments found</strong>
              <p>The doctor assignment API returned no assignments for this account. This list only displays assigned patients; it does not show the full hospital registration directory.</p>
            </div>
          ) : (
            <div className="doctor-patients-grid">
              {patientGroups.map((group) => (
                <article className="doctor-patient-card" key={group.patientId}>
                  <div className="doctor-patient-card-top">
                    <div className="doctor-patient-avatar"><UserRound size={22}/></div>
                    <div className="doctor-patient-identity">
                      <h3>{getPatientName(group.patient)}</h3>
                      <span>{group.patient.patient_code || `Patient ID: ${group.patientId}`}</span>
                    </div>
                  </div>
                  <div className="doctor-patient-card-meta">
                    <span>{group.assignments.length} linked visit{group.assignments.length === 1 ? "" : "s"}</span>
                    <span>Latest: {getDate(group.assignments[0]?.created_at || group.assignments[0]?.assigned_at)}</span>
                  </div>
                  <div className="doctor-patient-visit-list">
                    {group.assignments.map((assignment) => (
                      <div className="doctor-patient-visit" key={assignment.id}>
                        <div>
                          <strong>{assignment.chief_complaint || assignment.visit?.chief_complaint || "Visit assignment"}</strong>
                          <span>{getDate(assignment.created_at || assignment.assigned_at)}</span>
                        </div>
                        <span className={`doctor-patient-status status-${assignment.assignment_status.toLowerCase()}`}>
                          {assignment.assignment_status.replaceAll("_", " ")}
                        </span>
                      </div>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="doctor-patient-open"
                    disabled={!group.reviewAssignment}
                    onClick={() => openReview(group.reviewAssignment)}
                  >
                    {group.reviewAssignment ? "Open patient record" : "No reviewable assignment"}
                    <ArrowRight size={16}/>
                  </button>
                </article>
              ))}
            </div>
          )}
        </section>
      </main>
    </DashboardLayout>
  );
}
