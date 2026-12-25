import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Check, ChevronDown, RefreshCw, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../services/api";
import AdminPageLayout from "./dashboards/AdminPageLayout";
import "./DiseaseManagement.css";
import "./StaffManagement.css";

export default function AdminDiseaseManagement() {
  const navigate = useNavigate();
  const [status, setStatus] = useState("PENDING_REVIEW");
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const query = status ? `?status=${encodeURIComponent(status)}` : "";
      const response = await apiRequest(`/api/admin/doctor-disease-submissions${query}`, {
        accessToken: sessionStorage.getItem("intellitriage_access_token") || "",
      });
      setSubmissions(response?.submissions || []);
    } catch (err) {
      setError(err.message || "Unable to load disease submissions.");
    } finally {
      setLoading(false);
    }
  }, [status]);
  useEffect(() => {
    const timerId = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const review = async (item, decision) => {
    setBusyId(item.id); setError(""); setMessage("");
    try {
      const response = await apiRequest(`/api/admin/doctor-disease-submissions/${encodeURIComponent(item.id)}/review`, {
        method: "PATCH",
        accessToken: sessionStorage.getItem("intellitriage_access_token") || "",
        body: { decision },
      });
      setMessage(response?.message || `Disease ${decision.toLowerCase()}.`);
      await load();
    } catch (err) {
      setError(err.message || "Unable to review disease submission.");
    } finally {
      setBusyId("");
    }
  };

  return (
    <AdminPageLayout><div className="disease-management-page admin-disease-management">
      <header className="staff-page-heading"><div><span className="staff-eyebrow">ADMINISTRATION / DISEASE REVIEW</span><h1>Disease Management</h1><p>Review doctor-submitted academic disease suggestions.</p></div><div className="staff-heading-actions"><button type="button" onClick={() => navigate("/dashboard")}><ArrowLeft size={16} /> Dashboard</button><button type="button" onClick={load} disabled={loading}><RefreshCw size={16} /> Refresh</button></div></header>
      {error && <div className="disease-alert error" role="alert"><span>{error}</span><button type="button" onClick={load}>Retry</button></div>}
      {message && <p className="disease-alert success" role="status">{message}</p>}
      <section className="disease-card">
        <div className="disease-section-heading"><h2>Submitted diseases</h2><label className="disease-filter">Review status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="PENDING_REVIEW">Pending review</option><option value="APPROVED">Approved</option><option value="REJECTED">Rejected</option><option value="">All submissions</option></select></label></div>
        {loading ? <p className="disease-empty">Loading submissions…</p> : !submissions.length ? <p className="disease-empty">No submissions match this status.</p> : <div className="disease-submission-list">
          {submissions.map((item) => <article className="disease-submission" key={item.id}>
            <div className="disease-submission-top"><div><h3>{item.disease_name}</h3><small>Submitted by {item.submitted_by?.full_name || "Doctor"}{item.submitted_by?.staff_code ? ` · ${item.submitted_by.staff_code}` : ""}</small></div><span className={`disease-status ${String(item.review_status).toLowerCase()}`}>{item.review_status === "PENDING_REVIEW" ? "Pending" : item.review_status === "APPROVED" ? "Approved" : "Rejected"}</span></div>
            <div className="disease-submission-meta"><span>Department requested</span><strong>{item.department_requested}</strong><span>{item.symptoms?.length || 0} symptoms</span></div>
            {item.description && <p>{item.description}</p>}
            {item.review_status !== "PENDING_REVIEW" && <p className="disease-review-meta">Reviewed by {item.reviewed_by_profile?.full_name || "Administrator"}{item.reviewed_at ? ` · ${new Date(item.reviewed_at).toLocaleString()}` : ""}</p>}
            <details className="disease-symptom-details"><summary><ChevronDown size={15} /> View submitted symptoms</summary><ul>{(item.symptoms || []).map((symptom) => <li key={symptom.id}>{symptom.symptom_name}</li>)}</ul></details>
            {item.review_status === "PENDING_REVIEW" && <div className="disease-review-actions"><button type="button" className="disease-primary-button" disabled={busyId === item.id} onClick={() => review(item, "APPROVED")}><Check size={15} /> Approve</button><button type="button" className="disease-reject-button" disabled={busyId === item.id} onClick={() => review(item, "REJECTED")}><X size={15} /> Reject</button></div>}
          </article>)}
        </div>}
      </section>
    </div></AdminPageLayout>
  );
}
