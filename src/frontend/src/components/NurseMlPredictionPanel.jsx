import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  CheckCircle2,
  ClipboardList,
  RefreshCw,
  ShieldAlert,
  UserRound,
} from "lucide-react";
import { apiRequest } from "../services/api";
import "./NursePredictionReadOnly.css";

function display(value, fallback = "Not recorded") {
  return value === null || value === undefined || value === "" ? fallback : String(value);
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Not recorded"
    : date.toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
}

function normalizeKey(value) {
  return String(value || "").trim().toLowerCase().replace(/\s+/g, " ");
}

function mappingStatusLabel(value) {
  const labels = {
    UNMAPPED: "No academic demo mapping matches these candidates",
    PARTIAL: "Some predicted conditions have no demo mapping yet",
    COMPLETE: "All predicted conditions have demo mappings",
    AWAITING_DEMO_MAPPING: "Academic demonstration mapping not configured.",
    DEMO_CONFIGURED: "Academic demo mapping found",
    DEMO_ROUTES_READY: "Academic demo mappings are ready for doctor matching",
    PARTIALLY_CONFIGURED: "Some conditions are mapped; others need demo configuration",
    AWAITING_CLINICAL_MAPPING: "Clinician review needed for clinical routing",
    PARTIALLY_MAPPED: "Some conditions are mapped; others need clinical review",
    ROUTES_READY: "Approved clinical routes are ready for doctor matching",
    INCOMPLETE_CANDIDATE_MAPPING_REQUIRES_REVIEW: "Review required before choosing a specialty",
    APPROVED: "Approved route found",
    INVALID_APPROVED_MAPPING: "The approved route needs correction",
  };
  return labels[value] || String(value || "Not available").replaceAll("_", " ");
}

function latestVital(records) {
  if (!Array.isArray(records) || records.length === 0) return null;
  return [...records].sort(
    (a, b) => new Date(b.recorded_at || 0) - new Date(a.recorded_at || 0)
  )[0];
}

function getPatientName(patient) {
  return `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() || "Patient";
}

function observationValue(item) {
  if (item.numeric_value !== null && item.numeric_value !== undefined) {
    return `${item.numeric_value}${item.unit ? ` ${item.unit}` : ""}`;
  }
  if (item.text_value) return item.text_value;
  if (item.boolean_value !== null && item.boolean_value !== undefined) {
    return item.boolean_value ? "Yes" : "No";
  }
  return display(item.status);
}

function explainCandidate(candidate) {
  const supportingFeatures = Array.isArray(candidate?.supporting_features)
    ? candidate.supporting_features.filter((item) => typeof item === "string" && item.trim())
    : [];
  const opposingFeatures = Array.isArray(candidate?.opposing_features)
    ? candidate.opposing_features.filter((item) => typeof item === "string" && item.trim())
    : [];

  const explanationParts = [];

  if (supportingFeatures.length) {
    explanationParts.push(
      `The largest positive model-feature contributions are: ${supportingFeatures.join(", ")}.`
    );
  } else {
    explanationParts.push(
      "No positive model-feature contributions were returned for this candidate."
    );
  }

  if (opposingFeatures.length) {
    explanationParts.push(
      `Features that lowered this candidate's internal model score include: ${opposingFeatures.join(", ")}.`
    );
  }

  explanationParts.push(
    "These are learned TF-IDF model contributions, not clinical reasoning or a diagnosis."
  );

  return explanationParts.join(" ");
}

/**
 * The batch endpoint currently returns one group per speciality and can place
 * several departments inside that group. Assignment creation requires all
 * presentation keys in a request to share BOTH speciality and department.
 * Split the response into department-specific groups before rendering.
 */
function splitBySpecialityAndDepartment(groups) {
  const output = new Map();

  (Array.isArray(groups) ? groups : []).forEach((group) => {
    const speciality = String(group?.speciality || "").trim();
    const presentations = Array.isArray(group?.presentations) ? group.presentations : [];

    if (presentations.length > 0) {
      presentations.forEach((presentation) => {
        const department = String(
          presentation.department || group.department ||
          (Array.isArray(group.departments) && group.departments.length === 1 ? group.departments[0] : "")
        ).trim();
        const key = `${normalizeKey(speciality)}::${normalizeKey(department)}`;
        if (!output.has(key)) {
          output.set(key, {
            ...group,
            speciality,
            department,
            departments: department ? [department] : [],
            presentations: [],
            candidate_keys: [],
          });
        }
        const item = output.get(key);
        item.presentations.push(presentation);
        if (presentation.presentation_key && !item.candidate_keys.includes(presentation.presentation_key)) {
          item.candidate_keys.push(presentation.presentation_key);
        }
      });
      return;
    }

    const departments = Array.isArray(group?.departments) && group.departments.length
      ? group.departments
      : [group?.department || ""];
    departments.forEach((rawDepartment) => {
      const department = String(rawDepartment || "").trim();
      const key = `${normalizeKey(speciality)}::${normalizeKey(department)}`;
      if (!output.has(key)) {
        output.set(key, {
          ...group,
          speciality,
          department,
          departments: department ? [department] : [],
          presentations: [],
          candidate_keys: Array.isArray(group?.candidate_keys) ? group.candidate_keys : [],
        });
      }
    });
  });

  return Array.from(output.entries()).map(([key, group]) => ({ ...group, group_key: key }));
}

function SectionTitle({ number, icon: Icon, title }) {
  return (
    <div className="nurse-prediction-section-title">
      <span className="nurse-prediction-section-number">{number}</span>
      <Icon size={19} aria-hidden="true" />
      <h2>{title}</h2>
    </div>
  );
}

function VitalItem({ label, value, unit }) {
  const hasValue = value !== null && value !== undefined && value !== "";
  return (
    <article className="nurse-prediction-vital-item">
      <span>{label}</span>
      <strong>{hasValue ? `${value}${unit ? ` ${unit}` : ""}` : "Not recorded"}</strong>
    </article>
  );
}

export default function NurseMlPredictionPanel({
  patient,
  visit,
  patientId,
  visitId,
  assessmentId,
  observationRevision = 0,
}) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";

  const [symptoms, setSymptoms] = useState([]);
  const [observations, setObservations] = useState([]);
  const [medicalHistory, setMedicalHistory] = useState([]);
  const [vitals, setVitals] = useState(null);
  const [clinicalLoading, setClinicalLoading] = useState(true);
  const [clinicalError, setClinicalError] = useState("");

  const [prediction, setPrediction] = useState(null);
  const [predictionLoading, setPredictionLoading] = useState(false);
  const [predictionError, setPredictionError] = useState("");

  const [savedTriage, setSavedTriage] = useState(null);
  const [triageLoading, setTriageLoading] = useState(true);
  const [draftTriage, setDraftTriage] = useState(null);
  const [draftTriageLoading, setDraftTriageLoading] = useState(true);
  const [draftTriageError, setDraftTriageError] = useState("");

  const [recommendations, setRecommendations] = useState([]);
  const [mappingMeta, setMappingMeta] = useState(null);
  const [mappingLoading, setMappingLoading] = useState(false);
  const [mappingError, setMappingError] = useState("");
  const [selectedDoctors, setSelectedDoctors] = useState({});
  const [assigningKey, setAssigningKey] = useState("");
  const [assignmentStatuses, setAssignmentStatuses] = useState({});
  const [assignmentIds, setAssignmentIds] = useState({});
  const [existingAssignments, setExistingAssignments] = useState([]);
  const [predictionLinkErrors, setPredictionLinkErrors] = useState({});
  const [linkingPredictionKey, setLinkingPredictionKey] = useState("");

  const loadClinicalInformation = useCallback(async () => {
    if (!token || !patientId || !visitId) {
      setSymptoms([]);
      setObservations([]);
      setMedicalHistory([]);
      setVitals(null);
      setClinicalLoading(false);
      return;
    }

    setClinicalLoading(true);
    setClinicalError("");
    const observationUrl = `/api/nurse/visits/${encodeURIComponent(visitId)}/observations${assessmentId ? `?assessment_id=${encodeURIComponent(assessmentId)}` : ""}`;

    const requests = await Promise.allSettled([
      apiRequest(`/api/clinical/visits/${encodeURIComponent(visitId)}/symptoms`, { accessToken: token }),
      apiRequest(`/api/nurse/visits/${encodeURIComponent(visitId)}/vitals`, { accessToken: token }),
      apiRequest(observationUrl, { accessToken: token }),
      apiRequest(`/api/clinical/patients/${encodeURIComponent(patientId)}/medical-history`, { accessToken: token }),
    ]);

    const errors = [];

    if (requests[0].status === "fulfilled") {
      setSymptoms(Array.isArray(requests[0].value?.symptoms) ? requests[0].value.symptoms : []);
    } else {
      setSymptoms([]);
      errors.push("Symptoms could not be loaded.");
    }

    if (requests[1].status === "fulfilled") {
      setVitals(latestVital(requests[1].value?.vital_signs));
    } else {
      setVitals(null);
      errors.push("Vital signs could not be loaded.");
    }

    if (requests[2].status === "fulfilled") {
      setObservations(Array.isArray(requests[2].value?.observations) ? requests[2].value.observations : []);
    } else {
      setObservations([]);
      errors.push(requests[2].reason?.message || "Clinical observations could not be loaded.");
    }

    if (requests[3].status === "fulfilled") {
      setMedicalHistory(Array.isArray(requests[3].value?.medical_history) ? requests[3].value.medical_history : []);
    } else {
      setMedicalHistory([]);
      errors.push(requests[3].reason?.message || "Medical history could not be loaded.");
    }

    setClinicalError(errors.join(" "));
    setClinicalLoading(false);
  }, [token, patientId, visitId, assessmentId]);

  const loadSavedTriage = useCallback(async () => {
    if (!token || !assessmentId) {
      setSavedTriage(null);
      setTriageLoading(false);
      return;
    }

    setTriageLoading(true);
    try {
      const response = await apiRequest(
        `/api/triage/assessments/${encodeURIComponent(assessmentId)}`,
        { accessToken: token }
      );
      setSavedTriage(response?.assessment || null);
    } catch {
      // No saved completed assessment is a normal state. The draft evaluator
      // result is intentionally not used to select a triage colour.
      setSavedTriage(null);
    } finally {
      setTriageLoading(false);
    }
  }, [token, assessmentId]);

  const loadDraftTriage = useCallback(async () => {
    if (!token || !patientId || !visitId || !assessmentId) {
      setDraftTriage(null);
      setDraftTriageLoading(false);
      return;
    }

    setDraftTriageLoading(true);
    setDraftTriageError("");
    try {
      const response = await apiRequest("/api/triage/evaluate-from-records", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patientId,
          visit_id: visitId,
          assessment_id: assessmentId,
        },
      });
      setDraftTriage(response?.triage_result || null);
    } catch (error) {
      setDraftTriage(null);
      setDraftTriageError(error?.message || "Draft clinical review could not be loaded.");
    } finally {
      setDraftTriageLoading(false);
    }
  }, [token, patientId, visitId, assessmentId]);

  const loadDoctorRecommendations = useCallback(async (candidates) => {
    const normalizedCandidates = (Array.isArray(candidates) ? candidates : [])
      .map((candidate) => {
        const displayName = String(candidate?.condition || "").trim();
        return {
          presentation_key: displayName
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "_")
            .replace(/^_+|_+$/g, ""),
          display_name: displayName,
        };
      })
      .filter((candidate) => candidate.presentation_key);

    setMappingError("");
    setMappingMeta(null);
    setRecommendations([]);
    if (!normalizedCandidates.length || !token) {
      setMappingLoading(false);
      return;
    }

    setMappingLoading(true);
    try {
      // This nurse workflow is explicitly the academic demo path. Clinical
      // routing remains separate and continues to use the approved registry.
      const demoRouting = await apiRequest("/api/nurse/demo-routing/recommendations/batch", {
        method: "POST",
        accessToken: token,
        body: { candidates: normalizedCandidates },
      });

      if (!Array.isArray(demoRouting?.recommendation_groups)) {
        throw new Error(
          "Academic demo routing response is missing recommendation_groups. Check the backend demo-routing endpoint."
        );
      }

      setMappingMeta({
        routing_mode: demoRouting.routing_mode || "ACADEMIC_DEMO_ONLY",
        notice: demoRouting.notice || "ACADEMIC DEMONSTRATION ONLY. Not clinically validated.",
        recommendation_status: demoRouting.recommendation_status || "UNKNOWN",
        mapping_completeness: demoRouting.mapping_completeness || "UNKNOWN",
        candidate_results: Array.isArray(demoRouting.candidate_results)
          ? demoRouting.candidate_results
          : [],
        primary_speciality: null,
        priority_decision: null,
        priority_review_groups: [],
      });
      setRecommendations(splitBySpecialityAndDepartment(demoRouting.recommendation_groups));

      if (patientId && visitId) {
        const params = new URLSearchParams({ patient_id: patientId, visit_id: visitId });
        if (assessmentId) params.set("assessment_session_id", assessmentId);
        try {
          const savedAssignments = await apiRequest(
            `/api/nurse/demo-routing/assignments?${params.toString()}`,
            { accessToken: token }
          );
          setExistingAssignments(Array.isArray(savedAssignments?.assignments) ? savedAssignments.assignments : []);
        } catch {
          setExistingAssignments([]);
        }
      }
    } catch (error) {
      setMappingMeta(null);
      setRecommendations([]);
      setMappingError(error.message || "Approved clinical doctor recommendations could not be loaded.");
    } finally {
      setMappingLoading(false);
    }
  }, [token, patientId, visitId, assessmentId]);

  const loadSavedPrediction = useCallback(async () => {
    if (!token || !patientId || !visitId) {
      setPrediction(null);
      setPredictionLoading(false);
      return;
    }

    setPredictionLoading(true);
    setPredictionError("");
    setMappingError("");
    setMappingLoading(false);
    setPrediction(null);
    setRecommendations([]);
    setMappingMeta(null);
    setAssignmentStatuses({});
    setAssignmentIds({});
    setExistingAssignments([]);
    setPredictionLinkErrors({});
    setLinkingPredictionKey("");
    setSelectedDoctors({});

    try {
      const query = new URLSearchParams({
        patient_id: patientId,
        visit_id: visitId,
      });
      if (assessmentId) query.set("assessment_id", assessmentId);
      const response = await apiRequest(
        `/api/ml-demo/predictions/latest?${query.toString()}`,
        { accessToken: token }
      );
      const savedPrediction = response?.prediction;
      if (!savedPrediction) return;

      const restoredPrediction = {
        ...savedPrediction,
        saved_record: savedPrediction.saved_record || savedPrediction,
        prediction_output: Array.isArray(savedPrediction.prediction_output)
          ? savedPrediction.prediction_output
          : [],
        restored_from_history: true,
      };
      setPrediction(restoredPrediction);
      await loadDoctorRecommendations(restoredPrediction.prediction_output);
    } catch (error) {
      setPredictionError(error.message || "Saved prediction could not be restored for this visit.");
    } finally {
      setPredictionLoading(false);
    }
  }, [token, patientId, visitId, assessmentId, loadDoctorRecommendations]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadClinicalInformation();
      void loadSavedTriage();
      void loadDraftTriage();
      void loadSavedPrediction();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadClinicalInformation, loadSavedTriage, loadDraftTriage, loadSavedPrediction, observationRevision]);

  const generatePrediction = async () => {
    if (!token || !patientId || !visitId) {
      setPredictionError("Patient and visit details are required.");
      return;
    }
    if (!symptoms.length) {
      setPredictionError("No saved symptoms are available for prediction.");
      return;
    }

    setPredictionLoading(true);
    setPredictionError("");
    setMappingError("");
    setPrediction(null);
    setRecommendations([]);
    setMappingMeta(null);
    setAssignmentStatuses({});
    setAssignmentIds({});
    setExistingAssignments([]);
    setPredictionLinkErrors({});
    setLinkingPredictionKey("");
    setSelectedDoctors({});

    try {
      const response = await apiRequest("/api/ml-demo/predict", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patientId,
          visit_id: visitId,
          assessment_id: assessmentId || null,
          assessment_session_id: assessmentId || null,
        },
      });

      setPrediction(response);
      const candidates = Array.isArray(response?.prediction_output) ? response.prediction_output : [];
      await loadDoctorRecommendations(candidates);
    } catch (error) {
      setPredictionError(error.message || "Disease prediction could not be generated.");
    } finally {
      setPredictionLoading(false);
    }
  };

  const linkSavedPredictionToAssignment = async (assignmentId, groupKey) => {
    const predictionId = prediction?.saved_record?.id;
    if (!assignmentId || !predictionId) {
      throw new Error("The saved assignment ID or prediction result ID is missing.");
    }

    await apiRequest(
      `/api/ml-demo/assignments/${encodeURIComponent(assignmentId)}/prediction`,
      {
        method: "POST",
        accessToken: token,
        body: { prediction_result_id: predictionId },
      }
    );

    setPredictionLinkErrors((current) => {
      const next = { ...current };
      delete next[groupKey];
      return next;
    });
    setMappingError("");
  };

  const retryPredictionLink = async (groupKey) => {
    const assignmentId = assignmentIds[groupKey];
    if (!assignmentId) return;

    setLinkingPredictionKey(groupKey);
    setMappingError("");
    try {
      await linkSavedPredictionToAssignment(assignmentId, groupKey);
    } catch (error) {
      setPredictionLinkErrors((current) => ({
        ...current,
        [groupKey]: error.message || "Prediction link could not be saved.",
      }));
    } finally {
      setLinkingPredictionKey("");
    }
  };

  const requestDoctor = async (group) => {
    const groupKey = group.group_key;
    const doctorUserId = selectedDoctors[groupKey];
    const candidateKeys = group.candidate_keys || [];
    const firstCandidateKey = candidateKeys[0];

    const isAcademicDemo = mappingMeta?.routing_mode === "ACADEMIC_DEMO_ONLY";
    if (!isAcademicDemo && mappingMeta?.mapping_completeness !== "COMPLETE") {
      setMappingError("Doctor assignment is blocked because one or more predicted diseases do not have an active approved speciality mapping.");
      return;
    }
    if (!doctorUserId) {
      setMappingError("Select an available mapped doctor.");
      return;
    }
    if (
      !firstCandidateKey ||
      !candidateKeys.length ||
      !String(group.speciality || "").trim() ||
      !String(group.department || "").trim()
    ) {
      setMappingError("A mapped disease candidate, speciality and department are required for this assignment.");
      return;
    }

    setAssigningKey(groupKey);
    setMappingError("");
    try {
      const response = await apiRequest(isAcademicDemo
        ? "/api/nurse/demo-routing/assignments"
        : "/api/nurse/doctor-assignments", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patientId,
          visit_id: visitId,
          assessment_id: assessmentId || null,
          assessment_session_id: assessmentId || null,
          doctor_user_id: doctorUserId,
          presentation_keys: candidateKeys,
          speciality: group.speciality,
          department: group.department,
        },
      });

      const assignmentId = response?.assignment?.id;
      const status = String(response?.assignment?.assignment_status || "REQUESTED").toUpperCase();

      if (!assignmentId) {
        throw new Error("The assignment was created but the server did not return its ID. Contact the backend developer before retrying.");
      }

      setAssignmentIds((current) => ({ ...current, [groupKey]: assignmentId }));
      setAssignmentStatuses((current) => ({ ...current, [groupKey]: status }));
      setExistingAssignments((current) => [response.assignment, ...current.filter((item) => item.id !== assignmentId)]);

      try {
        await linkSavedPredictionToAssignment(assignmentId, groupKey);
      } catch (linkError) {
        setPredictionLinkErrors((current) => ({
          ...current,
          [groupKey]: linkError.message || "Prediction link could not be saved.",
        }));
        setMappingError(
          "The doctor request was created, but the exact prediction link failed. Use the Retry prediction link action on this assignment; do not create another assignment."
        );
      }
    } catch (error) {
      setMappingError(error.message || "Doctor assignment request could not be submitted.");
    } finally {
      setAssigningKey("");
    }
  };



  const triageColour = triageColourFromSavedRecord(savedTriage);
  const vitalItems = useMemo(() => [
    ["Temperature", vitals?.temperature, "°C"],
    ["Heart rate", vitals?.heart_rate, "bpm"],
    ["Respiratory rate", vitals?.respiratory_rate, "/min"],
    ["Blood pressure",
      vitals?.systolic_bp != null || vitals?.diastolic_bp != null
        ? `${display(vitals?.systolic_bp)}/${display(vitals?.diastolic_bp)}`
        : null,
      "mmHg"],
    ["Oxygen saturation", vitals?.oxygen_saturation, "%"],
    ["AVPU", vitals?.avpu, ""],
  ], [vitals]);

  return (
    <main className="nurse-prediction-page">
      <section className="nurse-prediction-section">
        <SectionTitle number="1" icon={UserRound} title="Patient Details" />
        <div className="nurse-prediction-patient-grid">
          <article><span>Patient name</span><strong>{getPatientName(patient)}</strong></article>
          <article><span>Patient code</span><strong>{display(patient?.patient_code)}</strong></article>
          <article><span>Age</span><strong>{display(patient?.age)}</strong></article>
          <article><span>Gender</span><strong>{display(patient?.gender)}</strong></article>
          <article><span>Visit ID</span><strong>{display(visitId)}</strong></article>
          <article><span>Chief complaint</span><strong>{display(visit?.chief_complaint)}</strong></article>
          <article><span>Visit date</span><strong>{formatDate(visit?.created_at)}</strong></article>
        </div>
      </section>

      <section className="nurse-prediction-section">
        <SectionTitle number="2" icon={ClipboardList} title="Patient Clinical Info" />
        {clinicalError && <p className="nurse-prediction-inline-error">{clinicalError}</p>}
        {clinicalLoading ? <p className="nurse-prediction-muted">Loading clinical information...</p> : (
          <>
            <div className="nurse-prediction-subsection">
              <h3>Symptoms</h3>
              {symptoms.length ? (
                <div className="nurse-prediction-record-grid">
                  {symptoms.map((item, index) => (
                    <article key={item.id || `${item.symptom_name}-${index}`}>
                      <strong>{display(item.symptom_name)}</strong>
                      <span>{display(item.description)}</span>
                      <small>{display(item.duration)} · {display(item.severity)} · {formatDate(item.onset_date)}</small>
                    </article>
                  ))}
                </div>
              ) : <p className="nurse-prediction-muted">No symptoms recorded.</p>}
            </div>

            <div className="nurse-prediction-subsection">
              <h3>Vital Signs</h3>
              {vitals ? (
                <>
                  <div className="nurse-prediction-vital-grid">
                    {vitalItems.map(([label, value, unit]) => (
                      <VitalItem key={label} label={label} value={value} unit={unit} />
                    ))}
                  </div>
                  <small className="nurse-prediction-muted">Recorded: {display(vitals.recorded_at)}</small>
                </>
              ) : <p className="nurse-prediction-muted">No vital signs recorded.</p>}
            </div>

            <div className="nurse-prediction-subsection">
              <h3>Clinical Observations</h3>
              {observations.length ? (
                <div className="nurse-prediction-record-grid">
                  {observations.map((item, index) => (
                    <article key={item.observation_id || `${item.observation_code}-${index}`}>
                      <strong>{display(item.observation_name || item.observation_code)}</strong>
                      <span>{display(item.status)} · {observationValue(item)}</span>
                      {item.notes && <small>{item.notes}</small>}
                    </article>
                  ))}
                </div>
              ) : <p className="nurse-prediction-muted">No clinical observations recorded.</p>}
            </div>

            <div className="nurse-prediction-subsection">
              <h3>Medical History</h3>
              {medicalHistory.length ? (
                <div className="nurse-prediction-record-grid">
                  {medicalHistory.map((item, index) => (
                    <article key={item.id || `${item.condition_name}-${index}`}>
                      <strong>{display(item.condition_name)}</strong>
                      <span>{display(item.description)}</span>
                      <small>{formatDate(item.diagnosed_date || item.created_at)} · {display(item.status)}</small>
                    </article>
                  ))}
                </div>
              ) : <p className="nurse-prediction-muted">No medical history recorded.</p>}
            </div>
          </>
        )}
        <button
          type="button"
          className="nurse-prediction-refresh"
          onClick={loadClinicalInformation}
          disabled={clinicalLoading}
        >
          <RefreshCw size={14} /> Refresh clinical info
        </button>
      </section>

      <section className="nurse-prediction-section">
        <SectionTitle number="3" icon={Activity} title="Disease Prediction" />
        {predictionError && <p className="nurse-prediction-inline-error">{predictionError}</p>}
        {!prediction ? (
          <div className="nurse-prediction-generate">
            <button
              type="button"
              onClick={generatePrediction}
              disabled={predictionLoading || clinicalLoading || symptoms.length === 0}
            >
              {predictionLoading ? "Checking saved prediction..." : "Generate Disease Prediction"}
            </button>
            {predictionLoading && <p className="nurse-prediction-muted">Checking this assessment for an existing saved prediction before generating a new one.</p>}
          </div>
        ) : (
          <>
            {prediction.prediction_output?.length ? (
              <div className="nurse-prediction-candidate-list">
                {prediction.prediction_output.map((item, index) => (
                  <article key={`${item.condition}-${index}`}>
                    <span className="nurse-prediction-candidate-rank">Candidate {index + 1}</span>
                    <h3>{display(item.condition)}</h3>
                    <span className="nurse-prediction-model-score">Internal model score: {item.model_score !== null && item.model_score !== undefined && item.model_score !== "" && Number.isFinite(Number(item.model_score)) ? Number(item.model_score).toFixed(3) : "Not returned"} (not a calibrated probability)</span>
                    <p>{explainCandidate(item)}</p>
                  </article>
                ))}
              </div>
            ) : <p className="nurse-prediction-muted">No disease candidates were returned.</p>}
            <div className="nurse-prediction-prediction-placement" role="status">
              <strong>Where this prediction appears</strong>
              <p>This saved research prediction is linked to this patient visit and appears in Nurse Prediction History. In academic demo mode, the assigned test doctor can review the same result after the nurse requests an assignment and the doctor accepts it.</p>
            </div>
          </>
        )}
      </section>

      <section className="nurse-prediction-section">
        <SectionTitle number="4" icon={ShieldAlert} title="Clinical Triage" />
        {triageColour ? (
          <>
            <div className="nurse-prediction-triage-grid">
              <article className={`nurse-prediction-triage red ${triageColour === "red" ? "active" : ""}`}>
                <span className="nurse-prediction-triage-dot" />
                <strong>RED</strong>
                <small>Emergency</small>
                {triageColour === "red" && <b>Current status</b>}
              </article>
              <article className={`nurse-prediction-triage yellow ${triageColour === "yellow" ? "active" : ""}`}>
                <span className="nurse-prediction-triage-dot" />
                <strong>YELLOW</strong>
                <small>Urgent</small>
                {triageColour === "yellow" && <b>Current status</b>}
              </article>
              <article className={`nurse-prediction-triage green ${triageColour === "green" ? "active" : ""}`}>
                <span className="nurse-prediction-triage-dot" />
                <strong>GREEN</strong>
                <small>Routine</small>
                {triageColour === "green" && <b>Current status</b>}
              </article>
            </div>
            <p className={`nurse-prediction-triage-current ${triageColour}`}>
              Saved triage status: {triageColour.toUpperCase()} ({display(savedTriage?.urgency_level)})
            </p>
          </>
        ) : (
          <div className="nurse-prediction-clinical-review" role="status" aria-live="polite">
            <div className="nurse-prediction-clinical-review-heading">
              <div>
                <strong>{triageLoading ? "Checking saved clinical triage" : "No final triage colour assigned"}</strong>
                <span>Draft clinical rules are available for clinician review. No urgency category is assigned while the protocol and rules await clinical approval.</span>
              </div>
              <button
                type="button"
                className="nurse-prediction-refresh"
                onClick={loadDraftTriage}
                disabled={draftTriageLoading || triageLoading}
              >
                <RefreshCw size={14} /> {draftTriageLoading ? "Reviewing..." : "Refresh review"}
              </button>
            </div>

            {draftTriageError && <p className="nurse-prediction-inline-error" role="alert">{draftTriageError}</p>}
            {draftTriageLoading && <p className="nurse-prediction-muted">Checking saved observations against draft review rules...</p>}

            {!draftTriageLoading && draftTriage && (
              <>
                <p className="nurse-prediction-clinical-review-summary">
                  {display(draftTriage.explanation?.summary, "Clinical review is pending.")}
                </p>
                {draftTriage.clinical_rule_review && (
                  <>
                    <p className="nurse-prediction-clinical-review-version">
                      Draft ruleset: {display(draftTriage.clinical_rule_review.ruleset_version)} · Review status: {display(draftTriage.clinical_rule_review.clinical_approval_status, "PENDING")}
                    </p>
                    {draftTriage.clinical_rule_review.candidate_matches?.length > 0 && (
                      <div className="nurse-prediction-draft-findings">
                        <strong>Automated rule matches — draft only</strong>
                        <ul>
                          {draftTriage.clinical_rule_review.candidate_matches.map((item, index) => (
                            <li key={`${item.rule_id || item.observation_name}-${index}`}>
                              <b>{display(item.source_category)} · {display(item.rule_id)}</b>: {display(item.description)}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {draftTriage.clinical_rule_review.high_risk_vital_signs?.length > 0 && (
                      <div className="nurse-prediction-draft-findings">
                        <strong>Automated vital-sign rule matches — draft only</strong>
                        <ul>
                          {draftTriage.clinical_rule_review.high_risk_vital_signs.map((item, index) => (
                            <li key={`${item.rule_id || item.vital_sign}-${index}`}>
                              <b>{display(item.vital_sign)}</b>: {display(item.value)} · {display(item.threshold)}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {draftTriage.clinical_rule_review.unassessed_observations?.length > 0 && (
                      <p className="nurse-prediction-clinical-review-version">
                        Unassessed or unknown findings: {draftTriage.clinical_rule_review.unassessed_observations.join(", ")}
                      </p>
                    )}
                    {draftTriage.clinical_rule_review.candidate_matches?.length === 0 && draftTriage.clinical_rule_review.high_risk_vital_signs?.length === 0 && (
                      <p className="nurse-prediction-muted">No draft candidate was returned. This does not establish low acuity or assign a routine status.</p>
                    )}
                  </>
                )}
                {draftTriage.missing_information?.length > 0 && (
                  <p className="nurse-prediction-clinical-review-version">
                    Missing information: {draftTriage.missing_information.join(", ")}
                  </p>
                )}
              </>
            )}

            <p className="nurse-prediction-clinical-review-notice">
              This is a draft comparison of saved observations for clinician review. It does not assign urgency or a final triage colour. Disease prediction is separate and does not set urgency.
            </p>
          </div>
        )}
      </section>

      <section className="nurse-prediction-section">
        <SectionTitle number="5" icon={UserRound} title="Academic Demo Doctor Matching" />
        <p className="nurse-prediction-muted">
          Academic demonstration mapping only — not clinically validated. Matching doctors come from the separate demo registry; clinical route approvals are not changed or bypassed.
        </p>
        {mappingError && (
          <div className="nurse-prediction-inline-error" role="alert">
            <p>Could not check academic demo mappings: {mappingError}</p>
            <button
              type="button"
              className="nurse-prediction-refresh"
              onClick={() => loadDoctorRecommendations(prediction?.prediction_output)}
              disabled={mappingLoading || !prediction?.prediction_output?.length}
            >
              <RefreshCw size={14} /> {mappingLoading ? "Checking..." : "Retry route check"}
            </button>
          </div>
        )}
        {mappingMeta && (
          <div className="nurse-prediction-mapping-summary" role="status">
            <div className="nurse-prediction-mapping-summary-heading">
              <div>
                <strong>Demo mapping lookup: {mappingStatusLabel(mappingMeta.mapping_completeness)}</strong>
                <span>{mappingMeta.mapping_completeness === "UNMAPPED"
                  ? "No active academic demo mapping matches these predicted conditions yet."
                  : mappingMeta.mapping_completeness === "PARTIAL"
                    ? "Configured demo conditions can still show a matching doctor; unmapped candidates are listed separately."
                    : "Checking approved test-doctor profiles, availability and schedules."}</span>
              </div>
              <button
                type="button"
                className="nurse-prediction-refresh"
                onClick={() => loadDoctorRecommendations(prediction?.prediction_output)}
                disabled={mappingLoading || !prediction?.prediction_output?.length}
              >
                <RefreshCw size={14} /> {mappingLoading ? "Checking..." : "Refresh demo matches"}
              </button>
            </div>
            <p><strong>Mode:</strong> ACADEMIC DEMONSTRATION ONLY · NOT CLINICALLY VALIDATED</p>
            <p><strong>Doctor match:</strong> {mappingStatusLabel(mappingMeta.recommendation_status)}</p>
            {mappingMeta.candidate_results.some((item) =>
              item.mapping_status !== "DEMO_CONFIGURED"
              || item.recommendation_status === "NO_ELIGIBLE_DOCTOR"
            ) && (
              <div>
                <strong>Predicted condition routing status</strong>
                <ul>
                  {mappingMeta.candidate_results
                    .filter((item) =>
                      item.mapping_status !== "DEMO_CONFIGURED"
                      || item.recommendation_status === "NO_ELIGIBLE_DOCTOR"
                    )
                    .map((item) => (
                      <li key={item.presentation_key}>
                        {display(item.display_name)}: {item.status_message || mappingStatusLabel(item.mapping_status)}
                      </li>
                    ))}
                </ul>
                {mappingMeta.candidate_results.some((item) => item.mapping_status !== "DEMO_CONFIGURED") && (
                  <div className="nurse-prediction-mapping-next-step" role="note">
                    <strong>Next steps</strong>
                    <ol>
                      <li>Ask an administrator to open <b>Academic Demo Mappings</b>.</li>
                      <li>Configure the condition, department, and an existing approved test-doctor specialty after the academic association is confirmed.</li>
                      <li>Return here and choose <b>Refresh demo matches</b>. Clinical routing remains separate.</li>
                    </ol>
                    <span>Demo mappings do not establish clinical validity or change the clinical route registry.</span>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
        {!prediction ? (
          <p className="nurse-prediction-muted">{predictionLoading ? "Checking this visit for a saved prediction..." : "No saved prediction is available for this assessment yet. Generate or load a saved prediction to check academic demo mappings."}</p>
        ) : mappingLoading ? (
          <p className="nurse-prediction-muted">Loading academic demo matches...</p>
        ) : recommendations.length ? (
          <div className="nurse-prediction-doctor-list">
            {recommendations.map((group) => {
              const groupKey = group.group_key;
              const doctors = Array.isArray(group.available_doctors) ? group.available_doctors : [];
              const otherDoctors = Array.isArray(group.other_doctors) ? group.other_doctors : [];
              const existingAssignment = existingAssignments.find((item) =>
                group.candidate_keys?.includes(item.presentation_key)
                && normalizeKey(item.speciality) === normalizeKey(group.speciality)
                && normalizeKey(item.department) === normalizeKey(group.department)
                && ["REQUESTED", "ACCEPTED", "COMPLETED"].includes(item.assignment_status)
              );
              const requestedStatus = assignmentStatuses[groupKey] || existingAssignment?.assignment_status;
              const canRequest = mappingMeta?.routing_mode === "ACADEMIC_DEMO_ONLY"
                && Boolean(group.candidate_keys?.length)
                && Boolean(group.department)
                && doctors.length > 0
                && !requestedStatus;
              return (
                <article className="nurse-prediction-doctor-card" key={groupKey}>
                  <div className="nurse-prediction-doctor-header">
                    {group.routing_tier && (
                      <span className="nurse-prediction-routing-tier">{String(group.routing_tier).replaceAll("_", " ")}</span>
                    )}
                    <div>
                      <span>Speciality</span>
                      <h3>{display(group.speciality)}</h3>
                    </div>
                    <div>
                      <span>Department</span>
                      <strong>{display(group.department)}</strong>
                    </div>
                  </div>
                  {group.presentations?.length > 0 && (
                    <p className="nurse-prediction-mapped-candidates">
                      Demo-mapped conditions: {group.presentations.map((item) => item.display_name).filter(Boolean).join(", ")}
                    </p>
                  )}
                  {group.demo_only && (
                    <p className="nurse-prediction-clinical-review-notice">Academic demonstration mapping — not clinically validated.</p>
                  )}
                  {requestedStatus ? (
                    <div className="nurse-prediction-requested">
                      <CheckCircle2 size={16} />
                      <strong>Assignment status: {requestedStatus}</strong>
                      {predictionLinkErrors[groupKey] && (
                        <div>
                          <p className="nurse-prediction-inline-error">
                            Prediction link: {predictionLinkErrors[groupKey]}
                          </p>
                          <button
                            type="button"
                            onClick={() => retryPredictionLink(groupKey)}
                            disabled={linkingPredictionKey === groupKey}
                          >
                            {linkingPredictionKey === groupKey
                              ? "Linking prediction..."
                              : "Retry prediction link"}
                          </button>
                        </div>
                      )}
                    </div>
                  ) : canRequest ? (
                    <div className="nurse-prediction-doctor-controls">
                      <label>
                        Available doctor
                        <select
                          value={selectedDoctors[groupKey] || ""}
                          onChange={(event) => setSelectedDoctors((current) => ({
                            ...current,
                            [groupKey]: event.target.value,
                          }))}
                        >
                          <option value="">Select doctor</option>
                          {doctors.map((doctor) => (
                            <option key={doctor.user_id} value={doctor.user_id}>
                              {display(doctor.full_name)} — {display(doctor.specialization)} · {Number(doctor.open_assignment_count || 0)} open case(s)
                            </option>
                          ))}
                        </select>
                      </label>
                      <button
                        type="button"
                        onClick={() => requestDoctor(group)}
                        disabled={assigningKey === groupKey}
                      >
                        {assigningKey === groupKey ? "Requesting..." : "Request Doctor"}
                      </button>
                    </div>
                  ) : (
                    <p className="nurse-prediction-muted">
                      {group.department
                        ? "Matching specialty exists, but no eligible doctor is currently available."
                        : "The academic demo mapping did not identify a department."}
                    </p>
                  )}
                  {otherDoctors.length > 0 && (
                    <div className="nurse-prediction-mapping-next-step" role="note">
                      <strong>Matching test doctors (not currently eligible)</strong>
                      <ul>
                        {otherDoctors.map((doctor) => (
                          <li key={doctor.user_id}>
                            {display(doctor.full_name)} — {display(doctor.specialization)} · {display(doctor.availability_status)} · {doctor.schedule_active_now ? "On shift" : "No active shift now"}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        ) : (
          <p className="nurse-prediction-muted">No doctor recommendations are available yet. Check the route status above, then refresh after any route review.</p>
        )}
      </section>
    </main>
  );
}

function triageColourFromSavedRecord(record) {
  if (
    record?.classification_status !== "APPROVED"
    || !record?.protocol_version
    || !record?.approval_reference
  ) return "";
  const urgency = normalizeKey(record?.urgency_level);
  if (urgency === "emergency") return "red";
  if (urgency === "urgent") return "yellow";
  if (urgency === "routine") return "green";
  return "";
}


