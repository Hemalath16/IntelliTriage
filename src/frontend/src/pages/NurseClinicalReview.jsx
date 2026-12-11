
import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  Activity,
  AlertCircle,
  ArrowLeft,
  BrainCircuit,
  CheckCircle2,
  Plus,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserRound,
  Users,
  CalendarDays,
  RefreshCw,
} from "lucide-react";

import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./NurseClinicalReview.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patients", icon: Users, path: "/registered-patients" },
  { name: "Create Visit", icon: CalendarDays, path: "/create-visit" },
  { name: "Medical History", icon: UserRound, path: "/medical-history" },
  { name: "Assessment History", icon: ShieldCheck, path: "/assessment-history" },
];

const OBSERVATION_CATALOG = [
  { value: "unresponsive", label: "Unresponsive", group: "RED criteria" },
  { value: "stridor", label: "Stridor", group: "RED criteria" },
  { value: "respiratory_distress", label: "Respiratory distress", group: "RED criteria" },
  { value: "central_cyanosis", label: "Central cyanosis", group: "RED criteria" },
  { value: "weak_fast_pulse", label: "Weak and fast pulse", group: "RED criteria" },
  { value: "heavy_bleeding", label: "Heavy bleeding", group: "RED criteria" },
  { value: "active_convulsions", label: "Active convulsions", group: "RED criteria" },
  { value: "hypoglycaemia", label: "Hypoglycaemia", group: "RED criteria" },
  { value: "high_risk_trauma", label: "High-risk trauma", group: "RED criteria" },
  { value: "poisoning_ingestion_or_dangerous_chemical_exposure", label: "Poisoning / dangerous chemical exposure", group: "RED criteria" },
  { value: "threatened_limb", label: "Threatened limb", group: "RED criteria" },
  { value: "snake_bite", label: "Snake bite", group: "RED criteria" },
  { value: "ecg_acute_ischaemia", label: "ECG with acute ischaemia, if done", group: "RED criteria" },
  { value: "violent_or_aggressive", label: "Violent or aggressive behaviour", group: "RED criteria" },
  { value: "acute_chest_pain", label: "Acute chest pain", group: "RED criteria" },
  { value: "acute_abdominal_pain", label: "Acute abdominal pain", group: "RED criteria" },
  { value: "capillary_refill_time", label: "Capillary refill time", group: "RED criteria", value_type: "NUMERIC", unit: "seconds" },

  { value: "mouth_throat_neck_swelling", label: "Mouth, throat or neck swelling", group: "YELLOW criteria" },
  { value: "wheezing", label: "Wheezing", group: "YELLOW criteria" },
  { value: "vomits_everything", label: "Vomits everything", group: "YELLOW criteria" },
  { value: "ongoing_diarrhoea", label: "Ongoing diarrhoea", group: "YELLOW criteria" },
  { value: "unable_to_feed_or_drink", label: "Unable to feed or drink", group: "YELLOW criteria" },
  { value: "severe_pallor", label: "Severe pallor", group: "YELLOW criteria" },
  { value: "ongoing_bleeding", label: "Ongoing bleeding", group: "YELLOW criteria" },
  { value: "recent_fainting", label: "Recent fainting", group: "YELLOW criteria" },
  { value: "altered_mental_status_or_agitation", label: "Altered mental status or agitation", group: "YELLOW criteria" },
  { value: "acute_general_weakness", label: "Acute general weakness", group: "YELLOW criteria" },
  { value: "acute_focal_neurologic_complaint", label: "Acute focal neurological complaint", group: "YELLOW criteria" },
  { value: "acute_visual_disturbance", label: "Acute visual disturbance", group: "YELLOW criteria" },
  { value: "severe_pain", label: "Severe pain", group: "YELLOW criteria" },
  { value: "new_rash_worsening_or_peeling", label: "New worsening rash or peeling", group: "YELLOW criteria" },
  { value: "visible_acute_limb_deformity", label: "Visible acute limb deformity", group: "YELLOW criteria" },
  { value: "open_fracture", label: "Open fracture", group: "YELLOW criteria" },
  { value: "suspected_dislocation", label: "Suspected dislocation", group: "YELLOW criteria" },
  { value: "other_trauma_or_burns", label: "Other trauma or burns", group: "YELLOW criteria" },
  { value: "urgent_surgical_diagnosis", label: "Diagnosis requiring urgent surgery", group: "YELLOW criteria" },
  { value: "sexual_assault", label: "Sexual assault", group: "YELLOW criteria" },
  { value: "acute_testicular_scrotal_pain_or_priapism", label: "Acute testicular / scrotal pain or priapism", group: "YELLOW criteria" },
  { value: "unable_to_pass_urine", label: "Unable to pass urine", group: "YELLOW criteria" },
  { value: "time_sensitive_prophylaxis_exposure", label: "Time-sensitive prophylaxis exposure", group: "YELLOW criteria" },
  { value: "pregnancy_referred_for_complications", label: "Pregnancy referred for complications", group: "YELLOW criteria" },

  { value: "altered_mental_status", label: "Altered mental status", group: "Combined disability criteria" },
  { value: "stiff_neck", label: "Stiff neck", group: "Combined disability criteria" },
  { value: "hypothermia_or_fever", label: "Hypothermia or fever", group: "Combined disability criteria" },
  { value: "headache", label: "Headache", group: "Combined disability criteria" },

  { value: "pregnancy_heavy_bleeding", label: "Pregnancy with heavy bleeding", group: "Pregnancy criteria" },
  { value: "pregnancy_severe_abdominal_pain", label: "Pregnancy with severe abdominal pain", group: "Pregnancy criteria" },
  { value: "pregnancy_seizures_or_altered_mental_status", label: "Pregnancy with seizures / altered mental status", group: "Pregnancy criteria" },
  { value: "pregnancy_severe_headache", label: "Pregnancy with severe headache", group: "Pregnancy criteria" },
  { value: "pregnancy_visual_changes", label: "Pregnancy with visual changes", group: "Pregnancy criteria" },
  { value: "pregnancy_active_labour", label: "Pregnancy with active labour", group: "Pregnancy criteria" },
  { value: "pregnancy_trauma", label: "Pregnancy with trauma", group: "Pregnancy criteria" },
];

const STATUS_OPTIONS = [
  { value: "YES", label: "Yes" },
  { value: "NO", label: "No" },
  { value: "UNKNOWN", label: "Unknown" },
  { value: "NOT_ASSESSED", label: "Not assessed" },
];

function createAssessmentId() {
  return globalThis.crypto?.randomUUID
    ? globalThis.crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function formatDate(value) {
  if (!value) return "Not recorded";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "Not recorded"
    : date.toLocaleString("en-IN");
}

function getPatientName(patient) {
  return [
    patient?.first_name || "",
    patient?.last_name || "",
  ].join(" ").trim() || "Patient name unavailable";
}

export default function NurseClinicalReview() {
  const navigate = useNavigate();
  const location = useLocation();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const initialPatient = location.state?.patient || null;

  const initialVisitId =
    location.state?.visit_id ||
    location.state?.visit?.id ||
    "";

  const [patients, setPatients] = useState([]);
  const [visits, setVisits] = useState([]);

  const [patientId, setPatientId] = useState(
    initialPatient?.id || ""
  );

  const [visitId, setVisitId] = useState(initialVisitId);

  const [assessmentId, setAssessmentId] = useState(
    location.state?.assessment_id || createAssessmentId()
  );

  const [observations, setObservations] = useState([]);
  const [savedObservationCount, setSavedObservationCount] = useState(0);

  const [draft, setDraft] = useState({
    code: "",
    status: "NOT_ASSESSED",
    value: "",
    notes: "",
  });

  const [triageResult, setTriageResult] = useState(null);
  const [prediction, setPrediction] = useState(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [predictionError, setPredictionError] = useState("");

  // ----------------------------------------------
  // LOAD PATIENTS AND VISITS INDEPENDENTLY
  // ----------------------------------------------

  const loadData = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    const results = await Promise.allSettled([
      apiRequest("/api/nurse/patients", {
        accessToken: token,
      }),
      apiRequest("/api/nurse/visits", {
        accessToken: token,
      }),
    ]);

    if (results[0].status === "fulfilled") {
      setPatients(results[0].value?.patients || []);
    } else {
      setError(
        results[0].reason?.message ||
          "Unable to load patients."
      );
    }

    if (results[1].status === "fulfilled") {
      setVisits(results[1].value?.visits || []);
    } else {
      setError((current) =>
        [
          current,
          results[1].reason?.message || "Unable to load visits.",
        ].filter(Boolean).join(" ")
      );
    }

    const authError = results.find(
      (item) =>
        item.status === "rejected" &&
        [401, 403].includes(item.reason?.status)
    );

    if (authError) {
      sessionStorage.removeItem("intellitriage_access_token");
      sessionStorage.removeItem("intellitriage_refresh_token");
      sessionStorage.removeItem("intellitriage_staff");
      navigate("/login", { replace: true });
    }

    setLoading(false);
  }, [token, navigate]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void loadData();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [loadData]);

  // ----------------------------------------------
  // SELECTED PATIENT AND VISITS
  // ----------------------------------------------

  const patientVisits = useMemo(
    () =>
      visits.filter(
        (visit) =>
          String(visit.patient_id) === String(patientId)
      ),
    [visits, patientId]
  );

  const selectedPatient =
    patients.find(
      (patient) => String(patient.id) === String(patientId)
    ) || initialPatient;

  const selectedDefinition = OBSERVATION_CATALOG.find(
    (item) => item.value === draft.code
  );

  // ----------------------------------------------
  // RESET WHEN PATIENT OR VISIT CHANGES
  // ----------------------------------------------

  const resetSession = (nextPatientId, nextVisitId) => {
    setPatientId(nextPatientId);
    setVisitId(nextVisitId);
    setAssessmentId(createAssessmentId());

    setObservations([]);
    setSavedObservationCount(0);

    setTriageResult(null);
    setPrediction(null);

    setError("");
    setMessage("");
    setPredictionError("");

    setDraft({
      code: "",
      status: "NOT_ASSESSED",
      value: "",
      notes: "",
    });
  };

  // ----------------------------------------------
  // ADD OBSERVATION
  // ----------------------------------------------

  const addObservation = () => {
    const definition = OBSERVATION_CATALOG.find(
      (item) => item.value === draft.code
    );

    if (!definition) {
      setError("Select an observation.");
      return;
    }

    if (
      observations.some(
        (item) => item.observation_code === definition.value
      )
    ) {
      setError("This observation is already in this assessment.");
      return;
    }

    const valueType = definition.value_type || "BOOLEAN";

    const item = {
      observation_code: definition.value,
      observation_name: definition.value,
      value_type: valueType,
      status: draft.status,
      unit: definition.unit || null,
      notes: draft.notes.trim() || null,
    };

    if (
      valueType === "BOOLEAN" &&
      ["YES", "NO"].includes(draft.status)
    ) {
      item.boolean_value = draft.status === "YES";
    }

    if (
      valueType === "NUMERIC" &&
      draft.status === "YES"
    ) {
      const numericValue = Number(draft.value);

      if (
        draft.value === "" ||
        !Number.isFinite(numericValue)
      ) {
        setError("Enter a valid measured numeric value.");
        return;
      }

      item.numeric_value = numericValue;
    }

    setObservations((current) => [...current, item]);

    setDraft({
      code: "",
      status: "NOT_ASSESSED",
      value: "",
      notes: "",
    });

    setTriageResult(null);
    setPrediction(null);
    setPredictionError("");
    setError("");
    setMessage("");
  };

  // ----------------------------------------------
  // SAVE OBSERVATIONS, EVALUATE AND REQUEST PREDICTION
  // ----------------------------------------------

  const saveAndEvaluate = async () => {
    if (!patientId || !visitId) {
      setError("Select a patient and visit first.");
      return;
    }

    if (!observations.length) {
      setError("Add at least one clinical observation.");
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");
    setPredictionError("");
    setTriageResult(null);
    setPrediction(null);

    try {
      // 1. Save observations not yet stored.
      if (observations.length > savedObservationCount) {
        const unsaved = observations.slice(
          savedObservationCount
        );

        await apiRequest(
          `/api/nurse/visits/${visitId}/observations`,
          {
            method: "POST",
            accessToken: token,
            body: {
              assessment_id: assessmentId,
              observations: unsaved,
            },
          }
        );

        setSavedObservationCount(observations.length);
      }

      // 2. Run existing draft/shadow IITT evaluator.
      const evaluation = await apiRequest(
        "/api/triage/evaluate-from-records",
        {
          method: "POST",
          accessToken: token,
          body: {
            patient_id: patientId,
            visit_id: visitId,
            assessment_id: assessmentId,
          },
        }
      );

      const result = evaluation?.triage_result || null;
      setTriageResult(result);

      setMessage(
        "Clinical observations were saved successfully."
      );

      // 3. Request separate disease prediction.
      // This endpoint does not depend on a final urgency classification.
      try {
        const predictionResponse = await apiRequest(
          `/api/nurse/visits/${visitId}/predict-disease`,
          {
            method: "POST",
            accessToken: token,
            body: {
              patient_id: patientId,
              assessment_id: assessmentId,
            },
          }
        );

        setPrediction(
          predictionResponse?.prediction || null
        );

        setMessage(
          "Clinical observations saved and patient-specific prediction result retrieved."
        );

      } catch (predictionErr) {
        setPredictionError(
          predictionErr?.message ||
            "Prediction is not available yet."
        );
      }

    } catch (err) {
      console.error("Clinical review error:", err);

      setError(
        err?.message ||
          "Unable to save clinical observations."
      );
    } finally {
      setBusy(false);
    }
  };

  const predictionItems =
    prediction?.prediction_output || [];

  // ----------------------------------------------
  // RENDER
  // ----------------------------------------------

  return (
    <DashboardLayout
      role="Nurse"
      staffName="Nurse"
      menuItems={MENU}
    >
      <div className="nurse-review-page">

        <header className="nurse-review-hero">
          <div>
            <span>CLINICAL WORKFLOW</span>
            <h1>Clinical Observation & Review</h1>
            <p>
              Save observations for the selected patient visit
              and view the available patient-specific model output.
            </p>
          </div>

          <button
            type="button"
            onClick={() => navigate("/dashboard")}
          >
            <ArrowLeft size={17} />
            Dashboard
          </button>
        </header>

        {error && (
          <div className="nurse-review-alert error" role="alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {message && (
          <div className="nurse-review-alert success" role="status">
            <CheckCircle2 size={18} />
            <span>{message}</span>
          </div>
        )}

        {/* PATIENT AND VISIT */}

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">01</span>
            <div>
              <h2>Patient and visit</h2>
              <p>
                All observations and predictions are associated
                with this patient's visit and assessment session.
              </p>
            </div>
          </div>

          <div className="nurse-review-select-grid">
            <label>
              Patient

              <select
                value={patientId}
                onChange={(event) =>
                  resetSession(event.target.value, "")
                }
                disabled={loading}
              >
                <option value="">Select patient</option>

                {patients.map((patient) => (
                  <option
                    key={patient.id}
                    value={patient.id}
                  >
                    {patient.patient_code || "No code"} —{" "}
                    {getPatientName(patient)}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Visit

              <select
                value={visitId}
                onChange={(event) =>
                  resetSession(patientId, event.target.value)
                }
                disabled={!patientId || loading}
              >
                <option value="">Select visit</option>

                {patientVisits.map((visit) => (
                  <option
                    key={visit.id}
                    value={visit.id}
                  >
                    {visit.chief_complaint || "Visit"} —{" "}
                    {formatDate(visit.created_at)}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {loading && (
            <p className="nurse-review-muted">
              Loading patients and visits...
            </p>
          )}

          {selectedPatient && visitId && (
            <div className="nurse-review-session">
              <span>Patient</span>
              <strong>{getPatientName(selectedPatient)}</strong>

              <span>Patient ID</span>
              <code>{patientId}</code>

              <span>Visit ID</span>
              <code>{visitId}</code>

              <span>Assessment session ID</span>
              <code>{assessmentId}</code>
            </div>
          )}

          {!loading && patientId && patientVisits.length === 0 && (
            <p className="nurse-review-inline-warning">
              This patient has no visit yet. Create a visit first.
            </p>
          )}
        </section>

        {/* OBSERVATIONS */}

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">02</span>
            <div>
              <h2>Structured clinical observations</h2>
              <p>
                Select an observation and record its observed status.
                Unknown and Not assessed must remain distinct.
              </p>
            </div>
          </div>

          <div className="nurse-observation-form">
            <label className="nurse-observation-full">
              Observation

              <select
                value={draft.code}
                onChange={(event) =>
                  setDraft((old) => ({
                    ...old,
                    code: event.target.value,
                    value: "",
                  }))
                }
              >
                <option value="">Select observation</option>

                {[
                  ...new Set(
                    OBSERVATION_CATALOG.map(
                      (item) => item.group
                    )
                  ),
                ].map((group) => (
                  <optgroup label={group} key={group}>
                    {OBSERVATION_CATALOG
                      .filter((item) => item.group === group)
                      .map((item) => (
                        <option
                          key={item.value}
                          value={item.value}
                        >
                          {item.label}
                        </option>
                      ))}
                  </optgroup>
                ))}
              </select>
            </label>

            <div className="nurse-observation-full">
              <span className="nurse-field-label">
                Observed status
              </span>

              <div className="nurse-observation-status-toggles">
                {STATUS_OPTIONS.map((item) => (
                  <button
                    type="button"
                    key={item.value}
                    className={
                      draft.status === item.value
                        ? "selected"
                        : ""
                    }
                    onClick={() =>
                      setDraft((old) => ({
                        ...old,
                        status: item.value,
                        value: "",
                      }))
                    }
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            {selectedDefinition?.value_type === "NUMERIC" &&
              draft.status === "YES" && (
                <label>
                  Measured value ({selectedDefinition.unit})

                  <input
                    type="number"
                    step="any"
                    value={draft.value}
                    onChange={(event) =>
                      setDraft((old) => ({
                        ...old,
                        value: event.target.value,
                      }))
                    }
                  />
                </label>
              )}

            <label className="nurse-observation-full">
              Factual note (optional)

              <input
                value={draft.notes}
                maxLength={500}
                onChange={(event) =>
                  setDraft((old) => ({
                    ...old,
                    notes: event.target.value,
                  }))
                }
                placeholder="Record factual observations only"
              />
            </label>

            <button
              type="button"
              className="nurse-add-observation"
              onClick={addObservation}
              disabled={!visitId || busy}
            >
              <Plus size={17} />
              Add observation
            </button>
          </div>

          <div className="nurse-observation-list">
            {observations.length === 0 ? (
              <div className="nurse-observation-empty">
                No observations added yet.
              </div>
            ) : (
              observations.map((item, index) => {
                const definition = OBSERVATION_CATALOG.find(
                  (catalogueItem) =>
                    catalogueItem.value === item.observation_code
                );

                return (
                  <article
                    key={`${item.observation_code}-${index}`}
                  >
                    <div>
                      <strong>
                        {definition?.label || item.observation_name}
                      </strong>

                      <small>
                        {item.status}
                        {item.numeric_value !== undefined
                          ? ` — ${item.numeric_value} ${item.unit || ""}`
                          : ""}
                      </small>
                    </div>

                    <button
                      type="button"
                      disabled={
                        index < savedObservationCount || busy
                      }
                      onClick={() =>
                        setObservations((current) =>
                          current.filter(
                            (_, rowIndex) => rowIndex !== index
                          )
                        )
                      }
                      aria-label="Remove observation"
                    >
                      <Trash2 size={16} />
                    </button>
                  </article>
                );
              })
            )}
          </div>

          <div className="nurse-review-actions">
            <span>
              {savedObservationCount} of {observations.length} saved
            </span>

            <button
              type="button"
              className="nurse-evaluate-button"
              onClick={saveAndEvaluate}
              disabled={
                busy ||
                !visitId ||
                observations.length === 0
              }
            >
              {busy ? (
                <RefreshCw size={17} />
              ) : (
                <BrainCircuit size={17} />
              )}

              {busy
                ? "Saving and processing..."
                : "Save observations and review"}
            </button>
          </div>
        </section>

        {/* CURRENT DRAFT TRIAGE REVIEW */}

        {triageResult && (
          <section className="nurse-review-panel">
            <div className="nurse-review-panel-heading">
              <span className="nurse-step">03</span>
              <div>
                <h2>Clinical evaluator response</h2>
                <p>
                  The existing Adult IITT evaluator is in
                  draft/shadow mode.
                </p>
              </div>
            </div>

            <div className="nurse-review-safety">
              <ShieldAlert size={19} />
              <p>
                Evaluation status:{" "}
                <strong>
                  {triageResult.evaluation_status || "Not available"}
                </strong>
                . This is not a final urgency category or diagnosis.
                Follow the facility's emergency protocol.
              </p>
            </div>
          </section>
        )}

        {/* DISEASE MODEL OUTPUT */}

        <section className="nurse-review-panel">
          <div className="nurse-review-panel-heading">
            <span className="nurse-step">04</span>
            <div>
              <h2>Patient-specific disease prediction</h2>
              <p>
                Output from the model registered for this patient's
                assessment session.
              </p>
            </div>
          </div>

          {predictionError ? (
            <div className="nurse-review-inline-warning">
              {predictionError}
            </div>
          ) : !prediction ? (
            <div className="nurse-observation-empty">
              Save the patient's observations to request a
              prediction. The model must also be trained,
              registered and clinically approved.
            </div>
          ) : predictionItems.length === 0 ? (
            <div className="nurse-observation-empty">
              The model returned no candidate labels.
            </div>
          ) : (
            <>
              <p>
                Model version:{" "}
                <strong>{prediction.model_version}</strong>
              </p>

              <div className="nurse-prediction-list">
                {predictionItems.map((item, index) => (
                  <article
                    key={`${item.condition}-${index}`}
                    className="nurse-prediction-item"
                  >
                    <div>
                      <strong>{item.condition}</strong>
                      <small>Candidate {index + 1}</small>
                    </div>

                    <span>
                      Model score:{" "}
                      {Number(item.model_score).toFixed(3)}
                    </span>
                  </article>
                ))}
              </div>

              <div className="nurse-review-safety">
                <ShieldCheck size={19} />
                <p>
                  These are model-generated decision-support
                  candidates, not a confirmed diagnosis. Scores
                  are not calibrated probabilities. A qualified
                  clinician must interpret the output.
                </p>
              </div>
            </>
          )}
        </section>
      </div>
    </DashboardLayout>
  );
}
