import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, Loader2 } from "lucide-react";
import { apiRequest } from "../services/api";
import "./MLPredictionIntegration.css";

export default function DoctorDiseasePredictionFeedback({ assignmentId }) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const [data, setData] = useState(null);
  const [feedbackStatus, setFeedbackStatus] = useState("");
  const [confirmedDiagnosis, setConfirmedDiagnosis] = useState("");
  const [feedbackNotes, setFeedbackNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async () => {
    if (!assignmentId || !token) return;
    setLoading(true);
    setError("");
    try {
      const response = await apiRequest(`/api/ml-demo/assignments/${encodeURIComponent(assignmentId)}/prediction`, { accessToken: token });
      setData(response);
    } catch (err) {
      setError(err.message || "Unable to load the prediction for this assignment.");
    } finally {
      setLoading(false);
    }
  }, [assignmentId, token]);

  useEffect(() => { void load(); }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    const predictionId = data?.prediction?.id;
    if (!predictionId) return;
    if (!feedbackStatus) {
      setError("Select a feedback result.");
      return;
    }
    if (["PARTIALLY_CORRECT", "INCORRECT"].includes(feedbackStatus) && !confirmedDiagnosis.trim()) {
      setError("Enter the diagnosis confirmed by your clinical review.");
      return;
    }
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      await apiRequest(`/api/ml-demo/predictions/${encodeURIComponent(predictionId)}/feedback`, {
        method: "POST",
        accessToken: token,
        body: {
          assignment_id: assignmentId,
          feedback_status: feedbackStatus,
          confirmed_diagnosis: confirmedDiagnosis.trim() || null,
          feedback_notes: feedbackNotes.trim() || null,
        },
      });
      setSuccess("Disease prediction feedback saved. It will be reviewed before any future model retraining.");
      setFeedbackStatus("");
      setConfirmedDiagnosis("");
      setFeedbackNotes("");
      await load();
    } catch (err) {
      setError(err.message || "Unable to save prediction feedback.");
    } finally {
      setSaving(false);
    }
  };

  const prediction = data?.prediction;
  const history = data?.feedback_history || [];

  return (
    <section className="ml-integration-card">
      <div className="ml-integration-heading">
        <span className="ml-integration-step"><Activity size={17} /></span>
        <div>
          <h2>Disease prediction and doctor feedback</h2>
          <p>Separate from existing triage urgency feedback.</p>
        </div>
      </div>

      <div className="ml-integration-warning"><AlertTriangle size={17} /> Research-only candidates do not replace the doctor's independent clinical assessment.</div>
      {error && <div className="ml-integration-message error">{error}</div>}
      {success && <div className="ml-integration-message success"><CheckCircle2 size={16} /> {success}</div>}

      {loading ? <p className="ml-doctor-empty"><Loader2 size={16} className="ml-spin" /> Loading prediction...</p>
        : !prediction ? <p className="ml-doctor-empty">{data?.message || "No research prediction is available for this assigned visit."}</p>
          : (
            <>
              <p className="ml-model-meta">Model: <strong>{prediction.model_version}</strong> · Generated: {prediction.created_at ? new Date(prediction.created_at).toLocaleString("en-IN") : "—"}</p>
              <div className="ml-candidate-list">
                {(prediction.prediction_output || []).map((item, index) => (
                  <article className="ml-candidate" key={`${item.condition}-${index}`}>
                    <div><small>Candidate {index + 1}</small><strong>{item.condition}</strong></div>
                    <span>Model score: {Number(item.model_score).toFixed(3)}</span>
                  </article>
                ))}
              </div>

              {data.assignment?.assignment_status === "ACCEPTED" || data.assignment?.assignment_status === "COMPLETED" ? (
                <form className="ml-feedback-form" onSubmit={submit}>
                  <h3>Submit your prediction feedback</h3>
                  <label>Assessment of prediction
                    <select value={feedbackStatus} onChange={(event) => setFeedbackStatus(event.target.value)} required>
                      <option value="">Select feedback</option>
                      <option value="CORRECT">Correct</option>
                      <option value="PARTIALLY_CORRECT">Partially correct</option>
                      <option value="INCORRECT">Incorrect</option>
                    </select>
                  </label>
                  {feedbackStatus && feedbackStatus !== "CORRECT" && (
                    <label>Clinician-confirmed diagnosis
                      <input value={confirmedDiagnosis} onChange={(event) => setConfirmedDiagnosis(event.target.value)} maxLength={250} required placeholder="Enter confirmed diagnosis" />
                    </label>
                  )}
                  <label>Clinical comments (optional)
                    <textarea value={feedbackNotes} onChange={(event) => setFeedbackNotes(event.target.value)} rows={3} maxLength={2000} placeholder="Document supporting clinical context" />
                  </label>
                  <button type="submit" disabled={saving || !feedbackStatus}>{saving ? "Saving feedback..." : "Save doctor feedback"}</button>
                </form>
              ) : (
                <p className="ml-doctor-empty">Accept the doctor assignment before submitting prediction feedback.</p>
              )}

              {history.length > 0 && (
                <div className="ml-feedback-history">
                  <h3>Previous prediction feedback</h3>
                  {history.map((item) => (
                    <article key={item.id}>
                      <strong>{item.feedback_status}</strong>
                      <span>{item.created_at ? new Date(item.created_at).toLocaleString("en-IN") : ""}</span>
                      {item.confirmed_diagnosis && <p>Confirmed diagnosis: {item.confirmed_diagnosis}</p>}
                      {item.feedback_notes && <p>{item.feedback_notes}</p>}
                    </article>
                  ))}
                </div>
              )}
            </>
          )}
    </section>
  );
}
