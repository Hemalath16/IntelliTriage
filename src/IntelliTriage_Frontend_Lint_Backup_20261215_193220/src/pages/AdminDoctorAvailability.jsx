import { useCallback, useEffect, useState } from "react";
import { Activity, Clock3, RefreshCw, ShieldCheck, UserCheck } from "lucide-react";
import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./AdminDoctorAvailability.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Staff Management", icon: UserCheck, path: "/staff-management" },
  { name: "Registered Patients", icon: Activity, path: "/registered-patients" },
  { name: "Manage Roles", icon: ShieldCheck, path: "/manage-roles" },
  { name: "Doctor Availability", icon: Clock3, path: "/admin/doctor-availability" },
  { name: "System Activity", icon: Activity, path: "/admin/activity" },
];
const STATUSES = ["AVAILABLE", "BUSY", "ON_BREAK", "LATE", "UNAVAILABLE", "ON_CALL"];

export default function AdminDoctorAvailability() {
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [doctors, setDoctors] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const result = await apiRequest("/api/admin/doctors/availability", { accessToken: token });
      setDoctors(result.doctors || []);
      const next = {};
      (result.doctors || []).forEach(d => {
        const a = d.availability || {};
        next[d.user_id] = {
          availability_status: a.availability_status || "STATUS_NOT_RECORDED",
          expected_available_at: a.expected_available_at ? new Date(a.expected_available_at).toISOString().slice(0, 16) : "",
          reason: a.reason || "",
        };
      });
      setDrafts(next);
    } catch (err) { setError(err.message || "Unable to load doctors."); }
    finally { setLoading(false); }
  }, [token]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const updateDraft = (id, field, value) => setDrafts(old => ({ ...old, [id]: { ...old[id], [field]: value } }));

  const save = async (doctor) => {
    const draft = drafts[doctor.user_id] || {};
    const needsTime = ["BUSY", "ON_BREAK", "LATE", "UNAVAILABLE"].includes(draft.availability_status);
    if (needsTime && !draft.expected_available_at) { setError(`Expected return/availability time is required for ${doctor.full_name}.`); return; }
    if (!draft.reason?.trim()) { setError(`Enter an administrative reason for ${doctor.full_name}.`); return; }
    setBusyId(doctor.user_id); setError(""); setMessage("");
    try {
      await apiRequest(`/api/admin/doctors/${doctor.user_id}/availability`, {
        method: "PATCH", accessToken: token,
        body: {
          availability_status: draft.availability_status,
          expected_available_at: draft.expected_available_at ? new Date(draft.expected_available_at).toISOString() : null,
          reason: draft.reason,
        },
      });
      setMessage(`Availability updated for ${doctor.full_name}.`);
      await load();
    } catch (err) { setError(err.message || "Unable to update doctor status."); }
    finally { setBusyId(""); }
  };

  return <DashboardLayout role="Administrator" menuItems={MENU}>
    <div className="admin-doctor-availability-page">
      <header><div><span>ADMINISTRATION / STAFF OPERATIONS</span><h1>Doctor Availability</h1><p>Record verified operational status for approved doctors, including breaks and late arrivals.</p></div><button type="button" onClick={load} disabled={loading}><RefreshCw size={16}/>Refresh</button></header>
      {error && <div className="admin-doctor-alert error">{error}</div>}
      {message && <div className="admin-doctor-alert success">{message}</div>}
      <div className="admin-doctor-note"><ShieldCheck size={18}/><p>Use this page only for verified attendance or operational updates. A status change is timestamped and attributed to the administrator. It does not replace the facility's attendance system.</p></div>
      {loading ? <div className="admin-doctor-empty">Loading approved doctors...</div> : doctors.length === 0 ? <div className="admin-doctor-empty">No approved doctors found.</div> : <div className="admin-doctor-grid">{doctors.map(doctor => {
        const draft = drafts[doctor.user_id] || {};
        const status = doctor.availability?.availability_status || "STATUS_NOT_RECORDED";
        return <article key={doctor.user_id}><div className="admin-doctor-card-head"><span className="admin-doctor-avatar">{(doctor.full_name || "D").charAt(0).toUpperCase()}</span><div><h3>{doctor.full_name}</h3><p>{doctor.staff_code} · {doctor.specialization || "Speciality not recorded"}</p></div><b className={`admin-doctor-status ${status.toLowerCase()}`}>{status.replaceAll("_", " ")}</b></div><div className="admin-doctor-fields"><label>Operational status<select value={draft.availability_status || "STATUS_NOT_RECORDED"} onChange={e => setDrafts(old => ({ ...old, [doctor.user_id]: { ...old[doctor.user_id], availability_status: e.target.value, expected_available_at: ["AVAILABLE", "ON_CALL"].includes(e.target.value) ? "" : old[doctor.user_id]?.expected_available_at } }))}><option value="STATUS_NOT_RECORDED" disabled>STATUS NOT RECORDED</option>{STATUSES.map(s => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}</select></label>{["BUSY", "ON_BREAK", "LATE", "UNAVAILABLE"].includes(draft.availability_status) && <label>Expected available time<input type="datetime-local" value={draft.expected_available_at || ""} onChange={e => updateDraft(doctor.user_id, "expected_available_at", e.target.value)}/></label>}<label className="admin-doctor-reason">Reason / attendance note<input value={draft.reason || ""} onChange={e => updateDraft(doctor.user_id, "reason", e.target.value)} placeholder="Required: verified reason"/></label></div><button type="button" onClick={() => save(doctor)} disabled={busyId === doctor.user_id}>{busyId === doctor.user_id ? "Saving..." : "Save verified status"}</button></article>;
      })}</div>}
    </div>
  </DashboardLayout>;
}
