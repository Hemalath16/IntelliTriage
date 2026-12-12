import { useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, Loader2, UserRound } from "lucide-react";
import { apiRequest } from "../services/api";
import "./MLPredictionIntegration.css";

function slugifyPresentation(value) {
  return String(value || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

export default function NurseMlPredictionPanel({ patientId, visitId, assessmentId }) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const [result, setResult] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [selectedDoctors, setSelectedDoctors] = useState({});
  const [busy, setBusy] = useState(false);
  const [assigningKey, setAssigningKey] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const runPrediction = async () => {
    if (!patientId || !visitId) {
      setError("Select a patient and visit before requesting a prediction.");
      return;
    }
    if (!token) {
      setError("Your session has expired. Please sign in again.");
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");
    setResult(null);
    setRecommendations([]);
    setSelectedDoctors({});

    try {
      const response = await apiRequest("/api/ml-demo/predict", {
        method: "POST",
        accessToken: token,
        body: { patient_id: patientId, visit_id: visitId },
      });
      setResult(response);
      setMessage("Research-only prediction saved for this patient visit.");

      const candidates = Array.isArray(response.prediction_output)
        ? response.prediction_output
        : [];

      // Existing backend only returns doctors when the presentation-to-speciality
      // mapping has been explicitly approved and the doctor is currently available.
      const matched = await Promise.all(candidates.map(async (candidate) => {
        const presentationKey = slugifyPresentation(candidate.condition);
        try {
          const rec = await apiRequest("/api/nurse/doctor-recommendations", {
            method: "POST",
            accessToken: token,
            body: { presentation_key: presentationKey },
          });
          return { ...rec, condition: candidate.condition, presentation_key: presentationKey };
        } catch (recommendationError) {
          return {
            condition: candidate.condition,
            presentation_key: presentationKey,
            recommendation_status: "LOOKUP_FAILED",
            message: recommendationError.message || "Unable to check doctor availability.",
            available_doctors: [],
            other_doctors: [],
          };
        }
      }));
      setRecommendations(matched);
    } catch (err) {
      setError(err.message || "Unable to generate the research prediction.");
    } finally {
      setBusy(false);
    }
  };

  const requestAssignment = async (recommendation) => {
    const doctorUserId = selectedDoctors[recommendation.presentation_key];
    if (!doctorUserId) {
      setError(`Select an available doctor for ${recommendation.condition}.`);
      return;
    }
    setAssigningKey(recommendation.presentation_key);
    setError("");
    setMessage("");
    try {
      await apiRequest("/api/nurse/doctor-assignments", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patientId,
          visit_id: visitId,
          assessment_id: assessmentId || null,
          doctor_user_id: doctorUserId,
          presentation_key: recommendation.presentation_key,
        },
      });
      setMessage(`Assignment request sent for ${recommendation.condition}. The doctor must accept it.`);
      setRecommendations((items) => items.map((item) => item.presentation_key === recommendation.presentation_key
        ? { ...item, assignment_requested: true }
        : item));
    } catch (err) {
      setError(err.message || "Unable to request the doctor assignment. Refresh availability and try again.");
    } finally {
      setAssigningKey("");
    }
  };

  const candidates = result?.prediction_output || [];

  return (
    <section className="ml-integration-card">
      <div className="ml-integration-heading">
        <span className="ml-integration-step">04</span>
        <div>
          <h2>Research-only disease prediction</h2>
          <p>Uses the symptom names already saved for this patient visit. Vital signs remain visible as clinical context.</p>
        </div>
      </div>

      <div className="ml-integration-warning" role="note">
        <AlertTriangle size={18} />
        <span>Research demonstration only. Candidates are not diagnoses; model scores are not calibrated probabilities and must not determine urgency, treatment or patient disposition.</span>
      </div>

      {error && <div className="ml-integration-message error" role="alert">{error}</div>}
      {message && <div className="ml-integration-message success" role="status">{message}</div>}

      <button type="button" className="ml-integration-primary" onClick={runPrediction} disabled={busy || !patientId || !visitId}>
        {busy ? <><Loader2 className="ml-spin" size={17} /> Generating prediction...</> : <><Activity size={17} /> Generate prediction from saved symptoms</>}
      </button>

      {result && (
        <>
          <div className="ml-integration-meta">
            <span>Model: <strong>{result.model_version}</strong></span>
            <span>Recognized symptoms: <strong>{(result.recognized_symptoms || []).join(", ") || "None"}</strong></span>
            {(result.unmapped_symptoms || []).length > 0 && (
              <span>Not mapped to this model: <strong>{result.unmapped_symptoms.join(", ")}</strong></span>
            )}
          </div>

          <div className="ml-candidate-list">
            {candidates.map((item, index) => (
              <article className="ml-candidate" key={`${item.condition}-${index}`}>
                <div>
                  <small>Candidate {index + 1}</small>
                  <strong>{item.condition}</strong>
                </div>
                <span>Model score: {Number(item.model_score).toFixed(3)}</span>
              </article>
            ))}
          </div>

          <div className="ml-availability-heading">
            <UserRound size={18} />
            <div>
              <strong>Doctor speciality and live availability</strong>
              <small>Only clinically approved disease-to-speciality mappings are used. Availability is rechecked when you request an assignment.</small>
            </div>
          </div>

          {recommendations.map((item) => (
            <article className="ml-doctor-recommendation" key={item.presentation_key}>
              <div className="ml-doctor-recommendation-title">
                <strong>{item.condition}</strong>
                <span>{item.mapping?.speciality || (item.recommendation_status === "AWAITING_CLINICAL_MAPPING" ? "Awaiting approved speciality mapping" : item.recommendation_status)}</span>
              </div>

              {item.assignment_requested ? (
                <div className="ml-integration-message success"><CheckCircle2 size={16} /> Assignment request sent. Awaiting doctor response.</div>
              ) : item.available_doctors?.length ? (
                <div className="ml-doctor-select-row">
                  <select
                    value={selectedDoctors[item.presentation_key] || ""}
                    onChange={(event) => setSelectedDoctors((old) => ({ ...old, [item.presentation_key]: event.target.value }))}
                  >
                    <option value="">Select an available doctor</option>
                    {item.available_doctors.map((doctor) => (
                      <option key={doctor.user_id} value={doctor.user_id}>
                        {doctor.full_name} — {doctor.specialization}
                      </option>
                    ))}
                  </select>
                  <button type="button" onClick={() => requestAssignment(item)} disabled={assigningKey === item.presentation_key}>
                    {assigningKey === item.presentation_key ? "Sending..." : "Request assignment"}
                  </button>
                </div>
              ) : (
                <p className="ml-doctor-empty">{item.message || (item.recommendation_status === "AWAITING_CLINICAL_MAPPING" ? "No clinically approved mapping is configured for this candidate." : "No currently available doctor was found for this approved mapping.")}</p>
              )}
            </article>
          ))}
        </>
      )}
    </section>
  );
}
