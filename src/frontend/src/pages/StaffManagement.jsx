import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Users, UserPlus, ShieldCheck, UserCheck, Clock3, Stethoscope, ArrowLeft,
  HeartPulse, Search, RefreshCw, Download, Eye, CheckCircle2,
  X, ChevronLeft, ChevronRight, ArrowUpDown, Mail, Phone,
  CalendarDays, Filter, ClipboardList
} from "lucide-react";
import { apiRequest } from "../services/api";
import AdminPageLayout from "./dashboards/AdminPageLayout";
import "./StaffManagement.css";

const PAGE_SIZE = 8;
const formatDate = (value) => {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
};

function StatusBadge({ status }) {
  const value = String(status || "unknown").toLowerCase();
  return <span className={`staff-status ${value}`}><i />{value}</span>;
}

function Stat({ icon: Icon, label, value, tone }) {
  return <div className={`staff-summary-card ${tone}`}><span className="staff-summary-icon"><Icon size={21} /></span><div><strong>{value}</strong><span>{label}</span></div></div>;
}

function StaffDetails({ staff, onClose }) {
  if (!staff) return null;
  const values = [
    ["Email address", staff.email || "Not provided", Mail],
    ["Phone number", staff.phone || "Not provided", Phone],
    ["Role", staff.role || "Not provided", ShieldCheck],
    ["Qualification", staff.qualification || "Not provided", ClipboardList],
    ["Professional registration", staff.professional_registration_number || "Not provided", ShieldCheck],
    ["Specialization", staff.specialization || "Not provided", Stethoscope],
    ["Registered", formatDate(staff.created_at), CalendarDays],
    ["Approved", formatDate(staff.approved_at), CheckCircle2],
  ];
  return <div className="staff-modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
    <section className="staff-modal" role="dialog" aria-modal="true" aria-labelledby="staff-detail-title">
      <header className="staff-modal-header"><div><span>STAFF PROFILE</span><h2 id="staff-detail-title">Staff Details</h2></div><button type="button" onClick={onClose} aria-label="Close"><X size={19} /></button></header>
      <div className="staff-modal-person"><div>{(staff.full_name || "S").charAt(0).toUpperCase()}</div><section><h3>{staff.full_name || "Unnamed staff"}</h3><p>{staff.staff_code || "Staff Code not assigned"}</p><StatusBadge status={staff.approval_status} /></section></div>
      <div className="staff-modal-grid">{values.map(([label, value, Icon]) => <div key={label}><span><Icon size={15} />{label}</span><strong>{value}</strong></div>)}</div>
      <footer><button type="button" onClick={onClose}>Close</button></footer>
    </section>
  </div>;
}

export default function StaffManagement() {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token");
  const [staff, setStaff] = useState([]);
  const [pending, setPending] = useState([]);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("all");
  const [status, setStatus] = useState("all");
  const [tab, setTab] = useState("all");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [approving, setApproving] = useState("");
  const [approvalTarget, setApprovalTarget] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    if (!token) { navigate("/login", { replace: true }); return; }
    setLoading(true); setError("");
    try {
      const [allResult, pendingResult] = await Promise.all([
        apiRequest("/api/staff/all", { accessToken: token }),
        apiRequest("/api/staff/pending", { accessToken: token })
      ]);
      setStaff(allResult.staff || []);
      setPending(pendingResult.pending_staff || []);
    } catch (err) {
      setError(err.message || "Unable to retrieve staff records.");
      if (err.status === 401) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally { setLoading(false); }
  }, [token, navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const stats = useMemo(() => ({
    total: staff.length,
    approved: staff.filter(x => x.approval_status === "approved").length,
    pending: pending.length,
    admins: staff.filter(x => x.role === "admin").length,
    doctors: staff.filter(x => x.role === "doctor").length,
    nurses: staff.filter(x => x.role === "nurse").length,
    receptionists: staff.filter(x => x.role === "receptionist").length,
  }), [staff, pending]);

  const filtered = useMemo(() => {
    let rows = [...staff];
    if (tab === "pending") rows = rows.filter(x => x.approval_status === "pending");
    if (tab === "approved") rows = rows.filter(x => x.approval_status === "approved");
    if (role !== "all") rows = rows.filter(x => x.role === role);
    if (status !== "all") rows = rows.filter(x => x.approval_status === status);
    const q = search.toLowerCase().trim();
    if (q) rows = rows.filter(x => [x.full_name, x.staff_code, x.email, x.phone, x.role, x.qualification, x.professional_registration_number].some(v => String(v || "").toLowerCase().includes(q)));
    rows.sort((a, b) => sort === "name"
      ? String(a.full_name || "").localeCompare(String(b.full_name || ""))
      : sort === "oldest"
        ? new Date(a.created_at || 0) - new Date(b.created_at || 0)
        : new Date(b.created_at || 0) - new Date(a.created_at || 0));
    return rows;
  }, [staff, tab, role, status, search, sort]);

  useEffect(() => {
    const timerId = window.setTimeout(() => setPage(1), 0);
    return () => window.clearTimeout(timerId);
  }, [tab, role, status, search, sort]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const visible = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const approve = async () => {
    if (!approvalTarget) return;
    const target = approvalTarget;
    setApprovalTarget(null); setApproving(target.user_id); setError(""); setNotice("");
    try {
      const result = await apiRequest(`/api/staff/${target.user_id}/approve`, { method: "POST", accessToken: token });
      setNotice(`${target.full_name} approved. Assigned Staff Code: ${result.staff_code}`);
      await load();
    } catch (err) { setError(err.message || "Staff approval failed."); }
    finally { setApproving(""); }
  };

  const exportCSV = () => {
    const headers = ["Staff ID", "Name", "Email", "Phone", "Role", "Qualification", "Professional Registration", "Specialization", "Status", "Registered", "Approved"];
    const keys = ["staff_code", "full_name", "email", "phone", "role", "qualification", "professional_registration_number", "specialization", "approval_status", "created_at", "approved_at"];
    const quote = value => `"${String(value ?? "").replace(/"/g, '""')}"`;
    const csv = [headers.map(quote).join(","), ...filtered.map(row => keys.map(key => quote(row[key])).join(","))].join("\r\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8;" }));
    const link = document.createElement("a"); link.href = url; link.download = "intellitriage_staff_directory.csv"; link.click(); URL.revokeObjectURL(url);
  };

  return <AdminPageLayout><div className="staff-management">
    <header className="staff-page-heading"><div><span className="staff-eyebrow">ADMINISTRATION / STAFF CONTROL</span><h1>Staff Management</h1><p>Review registrations, approve staff access and maintain the staff directory.</p></div><div className="staff-heading-actions"><button type="button" className="outline" onClick={() => navigate("/dashboard")}><ArrowLeft size={16} /> Dashboard</button><button type="button" onClick={() => navigate("/register")}><UserPlus size={16} /> Add Staff</button><button type="button" className="outline" onClick={load} disabled={loading}><RefreshCw size={16} /> Refresh</button></div></header>

    {error && <div className="staff-message error" role="alert"><span>{error}</span><button type="button" onClick={() => setError("")}><X size={16} /></button></div>}
    {notice && <div className="staff-message success" role="status"><span><CheckCircle2 size={16} />{notice}</span><button type="button" onClick={() => setNotice("")}><X size={16} /></button></div>}

    <section className="staff-summary">
      <Stat icon={Users} label="Total Staff" value={loading ? "—" : stats.total} tone="teal" />
      <Stat icon={UserCheck} label="Approved Staff" value={loading ? "—" : stats.approved} tone="blue" />
      <Stat icon={Clock3} label="Pending Approval" value={loading ? "—" : stats.pending} tone="orange" />
      <Stat icon={ShieldCheck} label="Administrators" value={loading ? "—" : stats.admins} tone="purple" />
      <Stat icon={Stethoscope} label="Doctors" value={loading ? "—" : stats.doctors} tone="indigo" />
      <Stat icon={HeartPulse} label="Nurses" value={loading ? "—" : stats.nurses} tone="pink" />
      <Stat icon={ClipboardList} label="Receptionists" value={loading ? "—" : stats.receptionists} tone="cyan" />
    </section>

    <section className="staff-panel">
      <div className="staff-panel-heading"><div><span className="staff-section-label">ACTION REQUIRED</span><h2>Pending Staff Approvals</h2><p>Review the application before granting staff access.</p></div><span className="staff-pending-count">{pending.length} pending</span></div>
      {loading && !pending.length ? <div className="staff-empty">Loading applications...</div> : pending.length ? <div className="staff-pending-list">{pending.map(item => <article className="staff-pending-row" key={item.user_id}><div className="staff-avatar">{(item.full_name || "S").charAt(0).toUpperCase()}</div><div className="staff-pending-info"><strong>{item.full_name}</strong><span>{item.email}</span><small>{item.role} · {item.qualification || "Qualification not supplied"}</small></div><div className="staff-pending-actions"><button type="button" className="staff-secondary-action" onClick={() => setSelected(item)}><Eye size={15} /> Details</button><button type="button" className="staff-primary-action" disabled={approving === item.user_id} onClick={() => setApprovalTarget(item)}><CheckCircle2 size={15} />{approving === item.user_id ? "Approving..." : "Approve"}</button></div></article>)}</div> : <div className="staff-empty"><CheckCircle2 size={25} /><strong>No pending applications</strong><span>New registrations will appear here.</span></div>}
    </section>

    <section className="staff-panel staff-directory">
      <div className="staff-panel-heading"><div><span className="staff-section-label">STAFF DATABASE</span><h2>Staff Directory</h2><p>Search staff records, filter by role and status, and export the results.</p></div><button type="button" className="staff-export-button" onClick={exportCSV} disabled={!filtered.length}><Download size={16} /> Export CSV</button></div>
      <div className="staff-tabs"><button type="button" className={tab === "all" ? "active" : ""} onClick={() => setTab("all")}>All Staff <b>{staff.length}</b></button><button type="button" className={tab === "approved" ? "active" : ""} onClick={() => setTab("approved")}>Approved <b>{stats.approved}</b></button><button type="button" className={tab === "pending" ? "active" : ""} onClick={() => setTab("pending")}>Pending <b>{stats.pending}</b></button></div>
      <div className="staff-filter-bar">
        <label className="staff-search"><Search size={17} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search name, ID, email, phone..." /><button type="button" onClick={() => setSearch("")} aria-label="Clear search"><X size={15} /></button></label>
        <label className="staff-filter"><Filter size={15} /><select value={role} onChange={e => setRole(e.target.value)}><option value="all">All roles</option><option value="admin">Admin</option><option value="doctor">Doctor</option><option value="nurse">Nurse</option><option value="receptionist">Receptionist</option></select></label>
        <label className="staff-filter"><select value={status} onChange={e => setStatus(e.target.value)}><option value="all">All statuses</option><option value="approved">Approved</option><option value="pending">Pending</option></select></label>
        <label className="staff-filter"><ArrowUpDown size={15} /><select value={sort} onChange={e => setSort(e.target.value)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="name">Name A–Z</option></select></label>
      </div>
      <div className="staff-table-scroll"><table className="staff-table"><thead><tr><th>Staff member</th><th>Staff ID</th><th>Role</th><th>Qualification</th><th>Registered</th><th>Status</th><th>Details</th></tr></thead><tbody>
        {loading && !staff.length ? <tr><td colSpan="7" className="staff-empty">Loading staff directory...</td></tr> : visible.length ? visible.map(item => <tr key={item.user_id}><td><div className="staff-table-person"><span>{(item.full_name || "S").charAt(0).toUpperCase()}</span><div><strong>{item.full_name}</strong><small>{item.email}</small></div></div></td><td><strong className="staff-code">{item.staff_code || "Not assigned"}</strong></td><td><span className={`staff-role-tag ${item.role}`}>{item.role}</span></td><td>{item.qualification || "—"}</td><td>{formatDate(item.created_at)}</td><td><StatusBadge status={item.approval_status} /></td><td><button type="button" className="staff-eye-button" onClick={() => setSelected(item)} aria-label={`View ${item.full_name}`}><Eye size={17} /></button></td></tr>) : <tr><td colSpan="7" className="staff-empty">No staff records match the selected filters.</td></tr>}
      </tbody></table></div>
      <footer className="staff-pagination"><span>Showing {filtered.length ? (page - 1) * PAGE_SIZE + 1 : 0}–{Math.min(page * PAGE_SIZE, filtered.length)} of {filtered.length} staff</span><div><button type="button" disabled={page <= 1} onClick={() => setPage(p => p - 1)} aria-label="Previous page"><ChevronLeft size={17} /></button><span>Page {page} of {pages}</span><button type="button" disabled={page >= pages} onClick={() => setPage(p => p + 1)} aria-label="Next page"><ChevronRight size={17} /></button></div></footer>
    </section>

    {approvalTarget && <div className="staff-modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) setApprovalTarget(null); }}><section className="staff-modal staff-confirm-modal" role="dialog" aria-modal="true" aria-labelledby="approve-title"><div className="staff-confirm-icon"><ShieldCheck size={26} /></div><h2 id="approve-title">Confirm staff approval</h2><p>Approve <strong>{approvalTarget.full_name}</strong> as a <strong>{approvalTarget.role}</strong>? The current backend approval process will assign their Staff Code.</p><footer><button type="button" className="staff-cancel-button" onClick={() => setApprovalTarget(null)}>Cancel</button><button type="button" className="staff-primary-action" onClick={approve}>Confirm approval</button></footer></section></div>}
    {selected && <StaffDetails staff={selected} onClose={() => setSelected(null)} />}
  </div></AdminPageLayout>;
}
