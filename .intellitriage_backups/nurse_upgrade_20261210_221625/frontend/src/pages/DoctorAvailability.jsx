import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, CalendarClock, CheckCircle2, Clock3, RefreshCw, ShieldCheck } from "lucide-react";
import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./DoctorAvailability.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patients", icon: Activity, path: "/registered-patients" },
  { name: "Symptom Assessment", icon: Activity, path: "/symptom-assessment" },
  { name: "Assessment History", icon: Activity, path: "/assessment-history" },
  { name: "My Availability", icon: CalendarClock, path: "/doctor/availability" },
];
const STATUS_OPTIONS = ["AVAILABLE", "BUSY", "ON_BREAK", "LATE", "UNAVAILABLE", "ON_CALL"];
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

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
    setLoading(true); setError("");
    try {
      const [a, s, q] = await Promise.all([
        apiRequest("/api/doctor/availability/me", { accessToken: token }),
        apiRequest("/api/doctor/schedules/me", { accessToken: token }),
        apiRequest("/api/doctor/assignments/me", { accessToken: token }),
      ]);
      const record = a.availability || {};
      setAvailability({
        availability_status: record.availability_status || "STATUS_NOT_RECORDED",
        expected_available_at: record.expected_available_at ? new Date(record.expected_available_at).toISOString().slice(0, 16) : "",
        reason: record.reason || "",
      });
      setSchedules(s.schedules || []);
      setAssignments(q.assignments || []);
    } catch (err) {
      setError(err.message || "Unable to load doctor availability.");
      if ([401, 403].includes(err.status)) navigate("/login", { replace: true });
    } finally { setLoading(false); }
  }, [token, navigate]);

  useEffect(() => { load(); }, [load]);

  const saveAvailability = async (event) => {
    event.preventDefault(); setSaving(true); setError(""); setMessage("");
    try {
      const expected = availability.expected_available_at
        ? new Date(availability.expected_available_at).toISOString()
        : null;
      await apiRequest("/api/doctor/availability/me", {
        method: "PATCH", accessToken: token,
        body: { availability_status: availability.availability_status, expected_available_at: expected, reason: availability.reason || null },
      });
      setMessage("Your availability status was updated.");
      await load();
    } catch (err) { setError(err.message || "Unable to update availability."); }
    finally { setSaving(false); }
  };

  const addSchedule = async (event) => {
    event.preventDefault(); setSaving(true); setError(""); setMessage("");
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

  const needsReturn = ["BUSY", "ON_BREAK", "LATE", "UNAVAILABLE"].includes(availability.availability_status);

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

  return <DashboardLayout role="Doctor" menuItems={MENU}>
    <div className="doctor-availability-page">
      <header className="doctor-availability-hero"><div><span>DOCTOR WORKSPACE / OPERATIONS</span><h1>My Availability & Duty Schedule</h1><p>Keep your current work status and shift schedule up to date for nurse-facing routing.</p></div><button type="button" onClick={load} disabled={loading}><RefreshCw size={16}/>{loading ? "Loading" : "Refresh"}</button></header>
      {error && <div className="doctor-availability-error" role="alert">{error}</div>}
      {message && <div className="doctor-availability-success" role="status"><CheckCircle2 size={17}/>{message}</div>}
      <section className="doctor-availability-panel">
        <div className="doctor-panel-title"><span><Activity size={20}/></span><div><h2>Current availability</h2><p>Update this when you start work, become busy, take a break or leave.</p></div></div>
        <form onSubmit={saveAvailability} className="doctor-availability-form">
          <label>Current status<select value={availability.availability_status} onChange={e => setAvailability(v => ({ ...v, availability_status: e.target.value, expected_available_at: ["AVAILABLE", "ON_CALL"].includes(e.target.value) ? "" : v.expected_available_at }))}><option value="STATUS_NOT_RECORDED" disabled>STATUS NOT RECORDED</option>{STATUS_OPTIONS.map(s => <option value={s} key={s}>{s.replaceAll("_", " ")}</option>)}</select></label>
          {needsReturn && <label>Expected available time<input type="datetime-local" value={availability.expected_available_at} onChange={e => setAvailability(v => ({ ...v, expected_available_at: e.target.value }))} required/></label>}
          <label className="doctor-availability-wide">Reason / handover note<input value={availability.reason} onChange={e => setAvailability(v => ({ ...v, reason: e.target.value }))} maxLength={300} placeholder="Optional operational note"/></label>
          <button type="submit" disabled={saving || loading}><ShieldCheck size={17}/>{saving ? "Saving..." : "Update my status"}</button>
        </form>
        <p className="doctor-availability-hint">A doctor marked as AVAILABLE is considered for matching only when an active duty schedule also covers the current time. ON_CALL is displayed separately and is not automatically assigned.</p>
      </section>
      <section className="doctor-availability-panel">
        <div className="doctor-panel-title"><span><CheckCircle2 size={20}/></span><div><h2>Patient assignment requests</h2><p>Accept or decline requests sent by nurses. Acceptance confirms your response, not a clinical decision.</p></div></div>
        {assignments.filter(item => item.assignment_status === "REQUESTED").length === 0 ? <div className="doctor-schedule-empty">No pending assignment requests.</div> : <div className="doctor-schedule-list">{assignments.filter(item => item.assignment_status === "REQUESTED").map(item => <article key={item.id}><div><strong>{item.patient?.patient_code || "Patient"} · {item.speciality}</strong><span>{item.patient ? `${item.patient.first_name || ""} ${item.patient.last_name || ""}` : item.patient_id} · {item.department}</span><small>{item.created_at ? new Date(item.created_at).toLocaleString() : ""}</small></div><div className="doctor-assignment-actions"><button type="button" onClick={() => respondToAssignment(item.id, "ACCEPTED")}>Accept</button><button type="button" onClick={() => respondToAssignment(item.id, "DECLINED")}>Decline</button></div></article>)}</div>}
      </section>
      <section className="doctor-availability-panel">
        <div className="doctor-panel-title"><span><CalendarClock size={20}/></span><div><h2>Weekly duty schedule</h2><p>Use local facility time. Default timezone is Asia/Kolkata.</p></div></div>
        <form className="doctor-schedule-form" onSubmit={addSchedule}>
          <label>Day<select value={schedule.day_of_week} onChange={e => setSchedule(s => ({ ...s, day_of_week: e.target.value }))}>{DAYS.map((day, index) => <option value={index} key={day}>{day}</option>)}</select></label>
          <label>Start time<input type="time" value={schedule.start_time} onChange={e => setSchedule(s => ({ ...s, start_time: e.target.value }))} required/></label>
          <label>End time<input type="time" value={schedule.end_time} onChange={e => setSchedule(s => ({ ...s, end_time: e.target.value }))} required/></label>
          <button type="submit" disabled={saving}><CalendarClock size={16}/>Add shift</button>
        </form>
        {loading ? <div className="doctor-schedule-empty">Loading schedule...</div> : schedules.length === 0 ? <div className="doctor-schedule-empty">No duty schedule recorded. Nurse routing will not treat you as currently shift-eligible until a schedule is added.</div> : <div className="doctor-schedule-list">{schedules.map(item => <article key={item.id}><div><strong>{DAYS[item.day_of_week] || "Day unavailable"}</strong><span>{String(item.start_time).slice(0, 5)} – {String(item.end_time).slice(0, 5)} ({item.timezone})</span></div><button type="button" onClick={() => removeSchedule(item.id)}>Remove</button></article>)}</div>}
      </section>
      <aside className="doctor-availability-notice"><Clock3 size={19}/><p>Availability is operational information entered by the doctor. It is not an automatic attendance detector. Late arrival needs a recorded LATE status and return estimate; staff should follow the facility's emergency escalation process regardless of this directory.</p></aside>
    </div>
  </DashboardLayout>;
}
