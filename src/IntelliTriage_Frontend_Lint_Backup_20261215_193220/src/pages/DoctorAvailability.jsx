import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, CalendarClock, CheckCircle2, Clock3, RefreshCw,
  ShieldCheck, UserCheck, XCircle, Stethoscope
} from "lucide-react";
import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./DoctorAvailability.css";

// Keep the same navigation entries and order as the Doctor Dashboard.
const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "My Patients", icon: UserCheck, path: "/doctor/patients" },
  { name: "My Availability", icon: CalendarClock, path: "/doctor/availability" },
  { name: "Clinical Routing", icon: Stethoscope, path: "/doctor/clinical-mappings" },
];

const STATUS_OPTIONS = [
  { value: "AVAILABLE", label: "Available", hint: "Can receive a new assignment", tone: "available" },
  { value: "BUSY", label: "Busy", hint: "Currently occupied", tone: "busy" },
  { value: "ON_BREAK", label: "On break", hint: "Lunch or scheduled break", tone: "break" },
  { value: "LATE", label: "Late", hint: "Not yet available for the scheduled shift", tone: "late" },
  { value: "UNAVAILABLE", label: "Unavailable", hint: "Not accepting assignments", tone: "unavailable" },
  { value: "ON_CALL", label: "On call", hint: "Follow the facility's on-call process", tone: "on-call" },
];
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not recorded";
  return date.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function DoctorAvailability() {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [availability, setAvailability] = useState({ availability_status: "STATUS_NOT_RECORDED", expected_available_at: "", reason: "" });
  const [schedules, setSchedules] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [schedule, setSchedule] = useState({ day_of_week: "0", start_time: "09:00", end_time: "17:00", timezone: "Asia/Kolkata" });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!token) { navigate("/login", { replace: true }); return; }
    setLoading(true);
    setError("");
    try {
      const [availabilityResult, scheduleResult, assignmentResult] = await Promise.all([
        apiRequest("/api/doctor/availability/me", { accessToken: token }),
        apiRequest("/api/doctor/schedules/me", { accessToken: token }),
        apiRequest("/api/doctor/assignments/me", { accessToken: token }),
      ]);
      const record = availabilityResult.availability || {};
      setAvailability({
        availability_status: record.availability_status || "STATUS_NOT_RECORDED",
        expected_available_at: record.expected_available_at ? new Date(record.expected_available_at).toISOString().slice(0, 16) : "",
        reason: record.reason || "",
      });
      setSchedules(scheduleResult.schedules || []);
      setAssignments(assignmentResult.assignments || []);
    } catch (err) {
      setError(err.message || "Unable to load doctor availability.");
      if ([401, 403].includes(err.status)) navigate("/login", { replace: true });
    } finally { setLoading(false); }
  }, [token, navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const needsReturn = ["BUSY", "ON_BREAK", "LATE", "UNAVAILABLE"].includes(availability.availability_status);

  const saveAvailability = async (event) => {
    event.preventDefault();
    if (!token) { navigate("/login", { replace: true }); return; }
    if (needsReturn && !availability.expected_available_at) {
      setError("Enter the expected time when you can become available again.");
      return;
    }
    setSaving(true); setError(""); setMessage("");
    try {
      await apiRequest("/api/doctor/availability/me", {
        method: "PATCH", accessToken: token,
        body: {
          availability_status: availability.availability_status,
          expected_available_at: availability.expected_available_at ? new Date(availability.expected_available_at).toISOString() : null,
          reason: availability.reason.trim() || null,
        },
      });
      setMessage("Your availability status was updated and recorded in the availability history.");
      await load();
    } catch (err) { setError(err.message || "Unable to update availability."); }
    finally { setSaving(false); }
  };

  const addSchedule = async (event) => {
    event.preventDefault();
    setSaving(true); setError(""); setMessage("");
    try {
      await apiRequest("/api/doctor/schedules/me", {
        method: "POST", accessToken: token,
        body: { ...schedule, day_of_week: Number(schedule.day_of_week), is_active: true },
      });
      setMessage("Duty schedule added.");
      await load();
    } catch (err) { setError(err.message || "Unable to add duty schedule."); }
    finally { setSaving(false); }
  };

  const removeSchedule = async (id) => {
    if (!window.confirm("Remove this duty schedule?")) return;
    setError(""); setMessage("");
    try {
      await apiRequest(`/api/doctor/schedules/me/${id}`, { method: "DELETE", accessToken: token });
      setMessage("Duty schedule removed.");
      await load();
    } catch (err) { setError(err.message || "Unable to remove schedule."); }
  };

  const respondToAssignment = async (assignmentId, decision) => {
    setError(""); setMessage("");
    try {
      await apiRequest(`/api/doctor/assignments/${assignmentId}/respond`, {
        method: "PATCH", accessToken: token, body: { decision },
      });
      setMessage(`Assignment request ${decision.toLowerCase()}.`);
      await load();
    } catch (err) { setError(err.message || "Unable to respond to assignment."); }
  };

  const completeAssignment = async (assignmentId) => {
    setError(""); setMessage("");
    try {
      await apiRequest(`/api/doctor/assignments/${assignmentId}/complete`, {
        method: "PATCH", accessToken: token, body: {},
      });
      setMessage("Assignment marked completed.");
      await load();
    } catch (err) { setError(err.message || "Unable to complete assignment."); }
  };

  const pending = assignments.filter((item) => item.assignment_status === "REQUESTED");
  const accepted = assignments.filter((item) => item.assignment_status === "ACCEPTED");

  return (
    <DashboardLayout role="Doctor" menuItems={MENU}>
      <div className="doctor-availability-page">
        <header className="doctor-availability-hero">
          <div><span>DOCTOR WORKSPACE / OPERATIONS</span><h1>My Availability & Duty Schedule</h1><p>Keep your work status and shift schedule up to date so nurse-facing routing can use current operational information.</p></div>
          <button type="button" onClick={load} disabled={loading}><RefreshCw size={17} />{loading ? "Loading…" : "Refresh"}</button>
        </header>

        {error && <div className="doctor-availability-alert error" role="alert"><XCircle size={18} />{error}</div>}
        {message && <div className="doctor-availability-alert success" role="status"><CheckCircle2 size={18} />{message}</div>}

        <section className="doctor-availability-panel">
          <div className="doctor-panel-title"><span><Activity size={21} /></span><div><h2>Current availability</h2><p>Update your status when starting work, becoming occupied, taking a break or leaving.</p></div></div>
          <form onSubmit={saveAvailability} className="doctor-availability-form">
            <div className="doctor-status-field"><span className="doctor-form-label">Select your current status</span><div className="doctor-status-toggle-grid" role="group" aria-label="Current doctor availability">{STATUS_OPTIONS.map((item) => <button type="button" key={item.value} className={`doctor-status-toggle ${item.tone} ${availability.availability_status === item.value ? "selected" : ""}`} aria-pressed={availability.availability_status === item.value} onClick={() => setAvailability((old) => ({ ...old, availability_status: item.value, expected_available_at: ["AVAILABLE", "ON_CALL"].includes(item.value) ? "" : old.expected_available_at }))}><strong>{item.label}</strong><small>{item.hint}</small></button>)}</div></div>
            {needsReturn && <label className="doctor-availability-wide">Expected return / available time<input type="datetime-local" value={availability.expected_available_at} onChange={(event) => setAvailability((old) => ({ ...old, expected_available_at: event.target.value }))} required /></label>}
            <label className="doctor-availability-wide">Reason / handover note <span className="doctor-optional">Optional unless required by hospital policy</span><input value={availability.reason} maxLength={300} onChange={(event) => setAvailability((old) => ({ ...old, reason: event.target.value }))} placeholder="e.g. scheduled lunch break, attending another patient" /></label>
            <button type="submit" className="doctor-primary-button" disabled={saving || loading}><ShieldCheck size={17} />{saving ? "Saving…" : "Update my status"}</button>
          </form>
          <p className="doctor-availability-hint">A doctor marked Available is considered for matching only when an active duty schedule covers the current time. On-call doctors follow the facility's separate escalation process. Status is self-reported, not automatic attendance detection.</p>
        </section>

        <section className="doctor-availability-panel">
          <div className="doctor-panel-title"><span><UserCheck size={21} /></span><div><h2>Patient assignment requests</h2><p>Accept or decline nurse requests. Mark an accepted assignment complete when your work on that request is finished.</p></div></div>
          {pending.length === 0 && accepted.length === 0 ? <div className="doctor-schedule-empty">No active assignment requests.</div> : <div className="doctor-schedule-list">{[...pending, ...accepted].map((item) => <article key={item.id}><div><strong>{item.patient?.patient_code || "Patient"} · {item.speciality}</strong><span>{item.patient ? `${item.patient.first_name || ""} ${item.patient.last_name || ""}`.trim() : item.patient_id} · {item.department}</span><small>{item.assignment_status} · {formatDate(item.created_at)}</small></div><div className="doctor-assignment-actions">{item.assignment_status === "REQUESTED" ? <><button type="button" onClick={() => respondToAssignment(item.id, "ACCEPTED")}>Accept</button><button type="button" className="decline" onClick={() => respondToAssignment(item.id, "DECLINED")}>Decline</button></> : <button type="button" onClick={() => completeAssignment(item.id)}>Mark completed</button>}</div></article>)}</div>}
        </section>

        <section className="doctor-availability-panel">
          <div className="doctor-panel-title"><span><CalendarClock size={21} /></span><div><h2>Weekly duty schedule</h2><p>Day numbering uses Monday as 0 through Sunday as 6. Times use the selected timezone.</p></div></div>
          <form className="doctor-schedule-form" onSubmit={addSchedule}>
            <label>Day<select value={schedule.day_of_week} onChange={(event) => setSchedule((old) => ({ ...old, day_of_week: event.target.value }))}>{DAYS.map((day, index) => <option value={index} key={day}>{day}</option>)}</select></label>
            <label>Start time<input type="time" value={schedule.start_time} onChange={(event) => setSchedule((old) => ({ ...old, start_time: event.target.value }))} required /></label>
            <label>End time<input type="time" value={schedule.end_time} onChange={(event) => setSchedule((old) => ({ ...old, end_time: event.target.value }))} required /></label>
            <button type="submit" className="doctor-primary-button" disabled={saving}><CalendarClock size={16} />Add shift</button>
          </form>
          {loading ? <div className="doctor-schedule-empty">Loading schedule…</div> : schedules.length === 0 ? <div className="doctor-schedule-empty">No duty schedule recorded. Nurse routing will not treat you as shift-eligible until a schedule is added.</div> : <div className="doctor-schedule-list">{schedules.map((item) => <article key={item.id}><div><strong>{DAYS[item.day_of_week] || "Day unavailable"}</strong><span>{String(item.start_time).slice(0, 5)} – {String(item.end_time).slice(0, 5)} ({item.timezone})</span></div><button type="button" className="doctor-remove-schedule" onClick={() => removeSchedule(item.id)}>Remove</button></article>)}</div>}
        </section>

        <aside className="doctor-availability-notice"><Clock3 size={19} /><p>Availability is operational information entered by the doctor or authorised administrator. A recorded status is not an automatic attendance detector. Late arrival requires a verified LATE update. Emergency escalation must follow facility policy and must not wait for a particular doctor.</p></aside>
      </div>
    </DashboardLayout>
  );
}
