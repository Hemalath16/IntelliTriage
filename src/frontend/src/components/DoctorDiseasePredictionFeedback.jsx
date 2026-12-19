import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, RefreshCw, ThumbsDown, ThumbsUp } from "lucide-react";
import { apiRequest } from "../services/api";
import "./DoctorDiseasePredictionFeedback.css";

function formatScore(value) {
  const score = Number(value);
  return Number.isFinite(score) ? score.toFixed(3) : "Not recorded";
}

export default function DoctorDiseasePredictionFeedback({ assignmentId, onDataLoaded }) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const [data, setData] = useState(null);
  const [decision, setDecision] = useState("");
  const [confirmedDiagnosis, setConfirmedDiagnosis] = useState("");
  const [comments, setComments] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async () => {
    if (!assignmentId || !token) {
      setLoading(false);
      onDataLoaded?.({ error: "Prediction history is not available for this session." });
      return;
    }
    setLoading(true);
    setError("");
    try {
      const response = await apiRequest(
        `/api/ml-demo/assignments/${encodeURIComponent(assignmentId)}/prediction`,
        { accessToken: token }
      );
      setData(response);
      onDataLoaded?.(response);
    } catch (err) {
      const message = err.message || "Unable to load the research prediction.";
      setError(message);
      onDataLoaded?.({ error: message });
    } finally {
      setLoading(false);
    }
  }, [assignmentId, token, onDataLoaded]);

  useEffect(() => {
    const timerId = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    const predictionId = data?.prediction?.id;
    if (!predictionId) return;
    if (!decision) {
      setError("Choose Agree, Disagree, or Partially correct.");
      return;
    }
    if (!confirmedDiagnosis.trim()) {
      setError("Enter a demonstration reference label.");
      return;
    }
    if (decision !== "agree" && !comments.trim()) {
      setError("Add comments explaining the partial or incorrect assessment.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const response = await apiRequest(
        `/api/ml-demo/predictions/${encodeURIComponent(predictionId)}/feedback`,
        {
          method: "POST",
          accessToken: token,
          body: {
            assignment_id: assignmentId,
            feedback_status: decision === "agree" ? "CORRECT" : decision === "partial" ? "PARTIALLY_CORRECT" : "INCORRECT",
            confirmed_diagnosis: confirmedDiagnosis.trim(),
            feedback_notes: comments.trim() || null,
          },
        }
      );
      setSuccess(response?.message || "Demonstration feedback saved.");
      setDecision("");
      setConfirmedDiagnosis("");
      setComments("");
      await load();
    } catch (err) {
      setError(err.message || "Unable to save prediction feedback.");
    } finally {
      setSaving(false);
    }
  };

  const prediction = data?.prediction;
  const candidates = Array.isArray(prediction?.prediction_output)
    ? prediction.prediction_output
    : [];
  const accepted = ["ACCEPTED", "COMPLETED"].includes(data?.assignment?.assignment_status);

  return (
    <section className="doctor-prediction-feedback">
      <div className="doctor-prediction-feedback-heading">
        <span><Activity size={18} /></span>
        <div>
          <h2>Research prediction feedback</h2>
          <p>Review the saved model output for this assigned visit.</p>
        </div>
        <button type="button" onClick={load} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      <div className="doctor-prediction-feedback-notice">
        <AlertTriangle size={17} />
        <p>Academic demonstration only. This feedback is for offline evaluation; it is not clinical validation and does not change the live model.</p>
      </div>

      {error && <div className="doctor-prediction-feedback-alert error" role="alert">{error}</div>}
      {success && <div className="doctor-prediction-feedback-alert success" role="status"><CheckCircle2 size={16} />{success}</div>}

      {loading ? (
        <p className="doctor-prediction-feedback-empty">Loading prediction…</p>
      ) : !prediction ? (
        <p className="doctor-prediction-feedback-empty">
          {data?.message || "No saved research prediction exists for this assigned visit."}
        </p>
      ) : (
        <>
          <p className="doctor-prediction-model">Model: <strong>{String(prediction.model_version || "").toLowerCase().includes("symbipredict") ? "SymbiPredict symptom model" : "Research disease prediction model"}</strong></p>

          <div className="doctor-prediction-candidates">
            {candidates.map((item, index) => (
              <article key={`${item.condition || "candidate"}-${index}`}>
                <small>Candidate {index + 1}</small>
                <strong>{item.condition || "Condition not recorded"}</strong>
                <span>Score: {formatScore(item.model_score)}</span>
              </article>
            ))}
          </div>

          {accepted ? (
            <form className="doctor-prediction-feedback-form" onSubmit={submit}>
              <h3>How does the prediction compare with your demonstration review?</h3>
              <div className="doctor-prediction-decision">
                <button type="button" className={decision === "agree" ? "selected agree" : ""} aria-pressed={decision === "agree"} onClick={() => setDecision("agree")}><ThumbsUp size={18} /> Agree</button>
                <button type="button" className={decision === "disagree" ? "selected disagree" : ""} aria-pressed={decision === "disagree"} onClick={() => setDecision("disagree")}><ThumbsDown size={18} /> Disagree</button>
                <button type="button" className={decision === "partial" ? "selected partial" : ""} aria-pressed={decision === "partial"} onClick={() => setDecision("partial")}><Activity size={18} /> Partially correct</button>
              </div>

              {decision && (
                <>
                  <label>Demonstration reference label
                    <input value={confirmedDiagnosis} onChange={(event) => setConfirmedDiagnosis(event.target.value)} maxLength={250} required placeholder="Enter the label for this academic demonstration" />
                  </label>
                  <label>Comments {decision === "agree" ? "(optional)" : "(required)"}
                    <textarea value={comments} onChange={(event) => setComments(event.target.value)} maxLength={2000} rows={3} required={decision !== "agree"} placeholder="Add brief review comments" />
                  </label>
                </>
              )}
              <button className="doctor-prediction-submit" type="submit" disabled={saving || !decision || !confirmedDiagnosis.trim()}>
                {saving ? "Saving feedback…" : "Save feedback"}
              </button>
            </form>
          ) : (
            <p className="doctor-prediction-feedback-empty">Accept the assignment before submitting prediction feedback.</p>
          )}

        </>
      )}
    </section>
  );
}
