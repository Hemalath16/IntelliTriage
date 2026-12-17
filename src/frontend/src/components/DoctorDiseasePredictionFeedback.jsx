import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, RefreshCw, ThumbsDown, ThumbsUp } from "lucide-react";
import { apiRequest } from "../services/api";
import "./DoctorDiseasePredictionFeedback.css";

export default function DoctorDiseasePredictionFeedback({ assignmentId }) {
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
    } catch (err) {
      setError(err.message || "Unable to load the research prediction.");
    } finally {
      setLoading(false);
    }
  }, [assignmentId, token]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    const predictionId = data?.prediction?.id;
    if (!predictionId) return;

    if (!decision) {
      setError("Choose whether you agree, partially agree, or disagree with the prediction.");
      return;
    }
    if (!confirmedDiagnosis.trim()) {
      setError("Enter the diagnosis confirmed by your clinical review.");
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
      setSuccess(response?.message || "Doctor-confirmed feedback saved for offline model review.");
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
  const history = data?.feedback_history || [];
  const accepted = ["ACCEPTED", "COMPLETED"].includes(data?.assignment?.assignment_status);

  return (
    <section className="doctor-prediction-feedback">
      <div className="doctor-prediction-feedback-heading">
        <span><Activity size={18}/></span>
        <div>
          <h2>Research prediction feedback</h2>
          <p>Record your agreement and the diagnosis confirmed by your clinical review.</p>
        </div>
        <button type="button" onClick={load} disabled={loading}><RefreshCw size={15}/>Refresh</button>
      </div>

      <div className="doctor-prediction-feedback-notice">
        <AlertTriangle size={17}/>
        <p>Feedback is stored for offline, clinician-reviewed model evaluation. It does not automatically retrain or modify the live model.</p>
      </div>

      {error && <div className="doctor-prediction-feedback-alert error" role="alert">{error}</div>}
      {success && <div className="doctor-prediction-feedback-alert success" role="status"><CheckCircle2 size={16}/>{success}</div>}

      {loading ? <p className="doctor-prediction-feedback-empty">Loading prediction…</p>
        : !prediction ? <p className="doctor-prediction-feedback-empty">{data?.message || "No saved research prediction exists for this assigned visit."}</p>
          : (
            <>
              <div className="doctor-prediction-meta">
                <span>Model: <strong>{prediction.model_version || "Not recorded"}</strong></span>
                <span>Mode: <strong>{prediction.mode || "RESEARCH_ONLY"}</strong></span>
                <span>Generated: <strong>{prediction.created_at ? new Date(prediction.created_at).toLocaleString("en-IN") : "Not recorded"}</strong></span>
              </div>

              {prediction.input_snapshot && (
                <div className="doctor-prediction-snapshot">
                  <h3>Inputs captured when this prediction was generated</h3>
                  <p>
                    Snapshot version: {prediction.input_snapshot_version || prediction.input_snapshot.snapshot_version || "Not recorded"}
                  </p>
                  <p>
                    Captured at: {prediction.input_snapshot.captured_at_utc
                      ? new Date(prediction.input_snapshot.captured_at_utc).toLocaleString("en-IN")
                      : "Not recorded"}
                  </p>
                  <p>
                    Symptoms supplied to the model: {
                      Array.isArray(prediction.input_snapshot.model_inputs?.reported_symptom_names)
                        ? prediction.input_snapshot.model_inputs.reported_symptom_names.join(", ")
                        : "Not recorded"
                    }
                  </p>
                  <p>
                    Vital signs were stored as clinical context only; they were not inputs to this symptom-only model.
                  </p>
                </div>
              )}

              <div className="doctor-prediction-candidates">
                {(prediction.prediction_output || []).map((item, index) => {
                  const supportingFeatures = Array.isArray(item.supporting_features)
                    ? item.supporting_features.filter((feature) => typeof feature === "string" && feature.trim())
                    : [];
                  const opposingFeatures = Array.isArray(item.opposing_features)
                    ? item.opposing_features.filter((feature) => typeof feature === "string" && feature.trim())
                    : [];

                  return (
                    <article key={`${item.condition}-${index}`}>
                      <small>Candidate {index + 1}</small>
                      <strong>{item.condition}</strong>
                      <span>Model score: {Number(item.model_score).toFixed(3)}</span>

                      {(supportingFeatures.length > 0 || opposingFeatures.length > 0) ? (
                        <div className="doctor-prediction-feature-groups">
                          {supportingFeatures.length > 0 && (
                            <div className="doctor-prediction-feature-group supporting">
                              <strong>Supporting model features</strong>
                              <ul>
                                {supportingFeatures.map((feature, featureIndex) => (
                                  <li key={`${feature}-${featureIndex}`}>{feature}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {opposingFeatures.length > 0 && (
                            <div className="doctor-prediction-feature-group opposing">
                              <strong>Features lowering the model score</strong>
                              <ul>
                                {opposingFeatures.map((feature, featureIndex) => (
                                  <li key={`${feature}-${featureIndex}`}>{feature}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      ) : (
                        <p className="doctor-prediction-no-features">
                          Feature contributions are unavailable for this saved prediction.
                          Newly generated predictions can include this model explanation.
                        </p>
                      )}
                    </article>
                  );
                })}
              </div>

              <div className="doctor-prediction-explanation-note">
                These features show how active TF-IDF terms contributed to the model's
                internal score for each candidate. They are not clinical reasoning,
                causal evidence, a diagnosis, or a substitute for independent clinical review.
              </div>

              {accepted ? (
                <form className="doctor-prediction-feedback-form" onSubmit={submit}>
                  <h3>Do you agree with this research prediction?</h3>
                  <div className="doctor-prediction-decision">
                    <button type="button" className={decision === "agree" ? "selected agree" : ""} aria-pressed={decision === "agree"} onClick={() => setDecision("agree")}><ThumbsUp size={18}/>Agree</button>
                    <button type="button" className={decision === "disagree" ? "selected disagree" : ""} aria-pressed={decision === "disagree"} onClick={() => setDecision("disagree")}><ThumbsDown size={18}/>Disagree</button>
                    <button type="button" className={decision === "partial" ? "selected partial" : ""} aria-pressed={decision === "partial"} onClick={() => setDecision("partial")}><Activity size={18}/>Partially correct</button>
                  </div>

                  {decision && (
                    <>
                      <label>Clinician-confirmed diagnosis
                        <input value={confirmedDiagnosis} onChange={(event) => setConfirmedDiagnosis(event.target.value)} maxLength={250} required placeholder="Enter the diagnosis confirmed by your clinical review"/>
                      </label>
                      {decision !== "agree" && (
                        <label>Correction comments
                          <textarea value={comments} onChange={(event) => setComments(event.target.value)} maxLength={2000} rows={4} required placeholder="Explain the clinical reason the prediction was incorrect."/>
                        </label>
                      )}
                      {decision === "agree" && (
                        <label>Comments (optional)
                          <textarea value={comments} onChange={(event) => setComments(event.target.value)} maxLength={2000} rows={3} placeholder="Optional supporting clinical comments"/>
                        </label>
                      )}
                    </>
                  )}
                  <button className="doctor-prediction-submit" type="submit" disabled={saving || !decision || !confirmedDiagnosis.trim()}>{saving ? "Saving feedback…" : "Save prediction feedback"}</button>
                </form>
              ) : (
                <p className="doctor-prediction-feedback-empty">Accept the assignment before submitting prediction feedback.</p>
              )}

              {history.length > 0 && (
                <div className="doctor-prediction-history">
                  <h3>Previously recorded prediction feedback</h3>
                  {history.map((item) => (
                    <article key={item.id}>
                      <div><strong>{item.feedback_status}</strong><span>{item.created_at ? new Date(item.created_at).toLocaleString("en-IN") : ""}</span></div>
                      {item.confirmed_diagnosis && <p>Confirmed diagnosis: {item.confirmed_diagnosis}</p>}
                      {item.feedback_notes && <p>Comments: {item.feedback_notes}</p>}
                    </article>
                  ))}
                </div>
              )}
            </>
          )}
    </section>
  );
}
