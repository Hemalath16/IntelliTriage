import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, RefreshCw } from "lucide-react";
import { apiRequest } from "../services/api";
import "./MLPredictionIntegration.css";

function nameOf(patient = {}) {
  return `${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient name unavailable";
}

export default function DoctorMlPredictionHistory() {
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const token = sessionStorage.getItem("intellitriage_access_token") || "";
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    setLoading(true);
    setError("");
    try {
      const response = await apiRequest("/api/doctor/dashboard/ml-predictions", { accessToken: token });
      setRows(Array.isArray(response.predictions) ? response.predictions : []);
    } catch (err) {
      setError(err.message || "Unable to load assigned patient predictions.");
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  return (
    <section className="ml-integration-card ml-history-card">
      <div className="ml-integration-heading">
        <span className="ml-integration-step"><Activity size={17} /></span>
        <div>
          <h2>Predictions for my assigned patients</h2>
          <p>Only visits assigned to your doctor account are listed. Feedback is submitted in the clinical review.</p>
        </div>
        <button type="button" className="ml-history-refresh" onClick={load} disabled={loading}>
          <RefreshCw size={15} className={loading ? "ml-spin" : ""} /> Refresh
        </button>
      </div>
      <div className="ml-integration-warning">Research-only model output. Review the patient's symptoms, history and vital signs before recording your independent clinical assessment.</div>
      {loading ? <p className="ml-doctor-empty">Loading assigned patient predictions...</p>
        : error ? <p className="ml-integration-message error">{error}</p>
          : rows.length === 0 ? <p className="ml-doctor-empty">No predictions are currently available for your assigned visits.</p>
            : (
              <div className="ml-history-table-wrap">
                <table className="ml-history-table">
                  <thead><tr><th>Patient</th><th>Visit complaint</th><th>Disease candidates</th><th>Assignment</th><th>Your feedback</th><th /></tr></thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={row.assignment.id}>
                        <td><strong>{nameOf(row.patient)}</strong><small>{row.patient?.patient_code || "No patient code"}</small></td>
                        <td>{row.visit?.chief_complaint || "Not recorded"}</td>
                        <td>{(row.prediction?.prediction_output || []).map((item) => item.condition).join(" · ") || "No candidates"}</td>
                        <td>{row.assignment.assignment_status}</td>
                        <td>{row.doctor_feedback?.feedback_status || "Pending"}</td>
                        <td><button type="button" onClick={() => navigate(`/doctor/assignments/${encodeURIComponent(row.assignment.id)}/review`)}>Review</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
    </section>
  );
}
