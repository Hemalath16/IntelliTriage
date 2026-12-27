import { useCallback, useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import BrandLogo from "../components/BrandLogo";
import { useDashboardNavigate, useDashboardWorkflowState } from "./dashboards/DashboardSectionContext";
import { ArrowLeft, ArrowRight, FileText, RefreshCw, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";
import "./VisitMedicalHistory.css";

const formatDate = (value) => {
  if (!value) return "Date not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date not recorded"
    : date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
};

export default function VisitMedicalHistory() {
  const navigate = useDashboardNavigate();
  const location = useLocation();
  const workflowState = useDashboardWorkflowState() || location.state || {};
  const patient = workflowState.patient || null;
  const visit = workflowState.visit || null;
  const visitId = workflowState.visit_id || visit?.id || "";
  const assessmentSessionId = workflowState.assessment_session_id || "";
  const accessToken = sessionStorage.getItem("intellitriage_access_token");

  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!accessToken) {
      navigate("/login", { replace: true });
      return;
    }
    if (!patient?.id || !visitId) {
      setError("Patient or visit context is missing. Return to Create Visit and continue the existing visit.");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError("");
    try {
      const result = await apiRequest(
        `/api/clinical/patients/${encodeURIComponent(patient.id)}/medical-history`,
        { accessToken }
      );
      setHistory(Array.isArray(result?.medical_history) ? result.medical_history : []);
    } catch (err) {
      setError(err.message || "Unable to load medical history.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, navigate, patient, visitId]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  if (!patient || !visitId) {
    return (
      <main className="visit-history-page">
        <section>
          <h1>Visit context missing</h1>
          <p>Open this step from the selected patient visit.</p>
          <button type="button" onClick={() => navigate("/create-visit")}>Back to visits</button>
        </section>
      </main>
    );
  }

  const continueToClinicalAssessment = () => {
    navigate("/symptom-assessment", {
      state: {
        patient,
        visit_id: visitId,
        visit,
        assessment_session_id: assessmentSessionId,
      },
    });
  };

  return (
    <main className="visit-history-page">
      <header className="visit-history-header">
        <BrandLogo className="workflow-header-brand" compactOnMobile />
        <button
          type="button"
          onClick={() => navigate("/vital-signs", { state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId } })}
        >
          <ArrowLeft size={16} /> Back to Vitals
        </button>
        <div>
          <span>VISIT WORKFLOW · STEP 4</span>
          <h1>Medical History Review</h1>
          <p>Review documented history for this patient. Do not infer missing diagnoses.</p>
        </div>
        <button type="button" onClick={load} disabled={loading}>
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      <section className="visit-history-patient">
        <div>
          <small>SELECTED PATIENT</small>
          <strong>{`${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient"}</strong>
          <span>{patient.patient_code || "Patient code unavailable"}</span>
        </div>
        <div>
          <small>CHIEF COMPLAINT</small>
          <strong>{visit?.chief_complaint || "Not recorded"}</strong>
          <span>Visit ID: {visitId}</span>
        </div>
      </section>

      {error && <div className="visit-history-error" role="alert">{error}</div>}

      <section className="visit-history-card">
        <div className="visit-history-title">
          <FileText size={21} />
          <div>
            <h2>Existing medical history</h2>
            <p>{loading ? "Loading documented records…" : `${history.length} saved record(s) found`}</p>
          </div>
        </div>

        {loading ? (
          <p className="visit-history-empty">Loading…</p>
        ) : history.length === 0 ? (
          <div className="visit-history-empty">
            <ShieldCheck size={26} />
            <strong>No medical history is recorded for this patient.</strong>
            <span>This step can be skipped. Continue using the same visit ID.</span>
          </div>
        ) : (
          <div className="visit-history-list">
            {history.map((item) => (
              <article key={item.id}>
                <div>
                  <strong>{item.condition_name || "Documented condition"}</strong>
                  <span>{formatDate(item.diagnosed_date || item.created_at)}</span>
                </div>
                <p>{item.description || "No description documented."}</p>
                <small>{item.status || "Status not recorded"}</small>
              </article>
            ))}
          </div>
        )}

        <div className="visit-history-actions">
          <button
            type="button"
            className="visit-history-secondary"
            onClick={() => navigate("/medical-history", { state: { patient, visit_id: visitId, visit } })}
          >
            Add documented medical history
          </button>
          <button
            type="button"
            className="visit-history-primary"
            disabled={loading}
            onClick={continueToClinicalAssessment}
          >
            Continue to Clinical Evaluation & ML Prediction <ArrowRight size={17} />
          </button>
        </div>
      </section>
    </main>
  );
}
