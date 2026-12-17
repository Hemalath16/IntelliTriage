import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  CalendarDays,
  RefreshCw,
  UserRound,
  Users,
  FileText,
  ShieldCheck,
} from "lucide-react";

import DashboardLayout from "./dashboards/DashboardLayout";
import NurseMlPredictionPanel from "../components/NurseMlPredictionPanel";
import { apiRequest } from "../services/api";
import "./NurseClinicalReview.css";
import "../components/MLPredictionIntegration.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patients", icon: Users, path: "/registered-patients" },
  { name: "Create Visit", icon: CalendarDays, path: "/create-visit" },
  { name: "Medical History", icon: FileText, path: "/medical-history" },
  { name: "Assessment History", icon: ShieldCheck, path: "/assessment-history" },
];

function patientName(patient) {
  return `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() || "Patient name unavailable";
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Not recorded" : date.toLocaleString("en-IN");
}

export default function NurseClinicalReview() {
  const navigate = useNavigate();
  const location = useLocation();
  const token = sessionStorage.getItem("intellitriage_access_token") || "";

  const initialPatient = location.state?.patient || null;
  const initialVisitId = location.state?.visit_id || location.state?.visit?.id || "";
  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);
  const [patientId, setPatientId] = useState(initialPatient?.id || "");
  const [visitId, setVisitId] = useState(initialVisitId);
  const [assessmentId, setAssessmentId] = useState(location.state?.assessment_id || "");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async (isRefresh = false) => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError("");

    try {
      const [patientResult, visitResult] = await Promise.all([
        apiRequest("/api/nurse/patients", { accessToken: token }),
        apiRequest("/api/nurse/visits", { accessToken: token }),
      ]);

      const patientRows = Array.isArray(patientResult?.patients) ? patientResult.patients : [];
      const visitRows = Array.isArray(visitResult?.visits) ? visitResult.visits : [];
      setPatients(patientRows);
      setVisits(visitRows);

    } catch (err) {
      setError(err?.message || "Unable to load patient visits.");
      if ([401, 403].includes(err?.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [token, navigate]);

  useEffect(() => {
    const initialLoad = window.setTimeout(() => {
      void loadData();
    }, 0);

    return () => window.clearTimeout(initialLoad);
  }, [loadData]);

  const patientVisits = useMemo(() => visits.filter((visit) => String(visit.patient_id) === String(patientId)), [visits, patientId]);
  const selectedPatient = patients.find((patient) => String(patient.id) === String(patientId)) || initialPatient;
  const selectedVisit = patientVisits.find((visit) => String(visit.id) === String(visitId)) || location.state?.visit || null;

  const changePatient = (nextPatientId) => {
    setPatientId(nextPatientId);
    setVisitId("");
    setAssessmentId("");
    setError("");
  };

  return (
    <DashboardLayout role="Nurse" staffName="Nurse" menuItems={MENU}>
      <main className="nurse-review-page nurse-ml-focused-page">
        <header className="nurse-review-hero">
          <div>
            <span>INTELLITRIAGE / NURSE WORKSPACE</span>
            <h1>Patient Prediction & Doctor Routing</h1>
            <p>Review the saved patient symptoms and vital signs, generate a research-only model output, and check doctors with an approved speciality route who are currently available.</p>
          </div>
          <div className="nurse-ml-header-actions">
            <button type="button" onClick={() => navigate("/dashboard")}>
              <ArrowLeft size={17} /> Dashboard
            </button>
            <button type="button" onClick={() => void loadData(true)} disabled={loading || refreshing}>
              <RefreshCw size={16} className={refreshing ? "ml-spin" : ""} /> Refresh
            </button>
          </div>
        </header>

        {error && (
          <div className="nurse-review-alert error" role="alert">
            <AlertCircle size={18} /><span>{error}</span>
          </div>
        )}

        <section className="nurse-review-panel nurse-ml-patient-selector">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">01</span>
            <div>
              <h2>Select patient visit</h2>
              <p>All information shown below is read from the selected patient's saved Supabase records.</p>
            </div>
          </div>

          <div className="nurse-review-select-grid">
            <label>
              Patient
              <select value={patientId} onChange={(event) => changePatient(event.target.value)} disabled={loading}>
                <option value="">Select patient</option>
                {patients.map((patient) => (
                  <option key={patient.id} value={patient.id}>
                    {patient.patient_code || "No code"} — {patientName(patient)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Visit
              <select value={visitId} onChange={(event) => { setVisitId(event.target.value); setAssessmentId(""); setError(""); }} disabled={!patientId || loading}>
                <option value="">Select visit</option>
                {patientVisits.map((visit) => (
                  <option key={visit.id} value={visit.id}>
                    {visit.chief_complaint || "Visit"} — {formatDate(visit.created_at)}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {loading && <p className="nurse-review-muted">Loading patient and visit records...</p>}
          {selectedPatient && visitId && (
            <div className="nurse-review-session nurse-ml-selected-patient">
              <span>Patient</span><strong>{patientName(selectedPatient)}</strong>
              <span>Patient code</span><strong>{selectedPatient.patient_code || "Not recorded"}</strong>
              <span>Chief complaint</span><strong>{selectedVisit?.chief_complaint || "Not recorded"}</strong>
              <span>Visit date</span><strong>{formatDate(selectedVisit?.created_at)}</strong>
            </div>
          )}
          {!loading && patientId && patientVisits.length === 0 && (
            <p className="nurse-review-inline-warning">No visits found for this patient. Create a visit before generating a prediction.</p>
          )}
        </section>

        {patientId && visitId ? (
          <NurseMlPredictionPanel
            key={`${patientId}-${visitId}-${assessmentId || "visit"}`}
            patient={selectedPatient}
            visit={selectedVisit}
            patientId={patientId}
            visitId={visitId}
            assessmentId={assessmentId}
          />
        ) : (
          <section className="nurse-review-panel nurse-ml-empty-prompt">
            <UserRound size={26} />
            <h2>Select a patient and visit to continue</h2>
            <p>The saved symptoms, structured assessment, vital signs, research-only prediction and doctor availability will appear here.</p>
          </section>
        )}
      </main>
    </DashboardLayout>
  );
}
