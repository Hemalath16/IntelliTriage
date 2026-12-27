import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  CheckCircle2,
  ClipboardList,
  RefreshCw,
  ShieldAlert,
  UserRound,
} from "lucide-react";
import { apiRequest } from "../services/api";
import PatientClinicalInformation from "./PatientClinicalInformation";
import {
  symptomsForAssessmentSession,
  symptomsFromClinicalResponse,
} from "../services/clinicalInformation";
import ProvisionalTriageResult from "./ProvisionalTriageResult";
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

function formatTimestamp(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toLocaleString("en-IN");
}

function normalizeKey(value) {
  return String(value || "").trim().toLowerCase().replace(/\s+/g, " ");
}

function normalizeSymptom(value) {
  return String(value || "")
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ");
}

function normalizeRecordedSymptomTerms(value) {
  return String(value || "")
    .split(/[,;]/)
    .map(normalizeSymptom)
    .filter(Boolean);
}

function formatPredictionError(error) {
  const status = Number(error?.status || 0);
  const predictionStatus = String(error?.data?.prediction_status || "").toUpperCase();
  if (status === 401 || status === 403) {
    return "Authentication failed or clinical staff access is unavailable. Sign in again and retry.";
  }
  if (status === 422 || predictionStatus === "INSUFFICIENT_OR_UNMAPPED_SYMPTOMS" || predictionStatus === "NO_SAVED_SYMPTOMS") {
    return error?.message || "No recorded symptom matches the supported model vocabulary. Select a supported symptom in Symptom Assessment.";
  }
  if (status === 400) {
    return error?.message || "The prediction request is invalid. Refresh the selected patient, visit and assessment session, then retry.";
  }
  if (status === 409) {
    return error?.message || "The assessment session is closed or no longer valid. Refresh the assessment and retry.";
  }
  if (status >= 500) {
    return error?.message || "The prediction service could not complete the request. Please retry later.";
  }
  if (error instanceof TypeError || error?.message === "Failed to fetch") {
    return "Cannot reach the IntelliTriage API. Check that Flask is running and that the frontend origin is allowed by CORS.";
  }
  return error?.message || "Disease prediction could not be generated.";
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

function vitalDisplay(vitals, name) {
  if (name === "blood_pressure") {
    const systolic = vitals?.systolic_bp;
    const diastolic = vitals?.diastolic_bp;
    if (systolic == null && diastolic == null) return null;
    return `${systolic ?? "—"}/${diastolic ?? "—"}`;
  }
  return vitals?.[name];
}

function getPatientName(patient) {
  return `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim() || "Patient";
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

export default function NurseMlPredictionPanel({
  patient,
  visit,
  patientId,
  visitId,
  assessmentId,
  assessmentSessionReady = false,
  structuredObservationsSection,
  observationsSaved = false,
  observationRevision = 0,
}) {
  const token = sessionStorage.getItem("intellitriage_access_token") || "";

  const [symptoms, setSymptoms] = useState([]);
  const [supportedSymptoms, setSupportedSymptoms] = useState([]);
  const [vocabularyLoading, setVocabularyLoading] = useState(true);
  const [vocabularyError, setVocabularyError] = useState("");
  const [medicalHistory, setMedicalHistory] = useState([]);
  const [vitals, setVitals] = useState(null);
  const [clinicalLoading, setClinicalLoading] = useState(true);
  const [clinicalError, setClinicalError] = useState("");
  const [symptomsError, setSymptomsError] = useState("");

  const [prediction, setPrediction] = useState(null);
  const [predictionLoading, setPredictionLoading] = useState(false);
  const [predictionError, setPredictionError] = useState("");
  const predictionRequestRef = useRef(false);

  const [savedTriage, setSavedTriage] = useState(null);
  const [triageLoading, setTriageLoading] = useState(true);
  const [draftTriage, setDraftTriage] = useState(null);
  const [draftTriageLoading, setDraftTriageLoading] = useState(false);
  const [draftTriageError, setDraftTriageError] = useState("");
  const draftTriageRequestRef = useRef(0);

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
  const supportedSymptomKeys = useMemo(
    () => new Set(supportedSymptoms.map(normalizeSymptom)),
    [supportedSymptoms]
  );
  const activeSessionSymptoms = useMemo(
    () => symptomsForAssessmentSession(symptoms, assessmentSessionReady ? assessmentId : ""),
    [symptoms, assessmentId, assessmentSessionReady]
  );
  const supportedRecordedSymptoms = activeSessionSymptoms.filter((item) =>
    normalizeRecordedSymptomTerms(item?.symptom_name).some((term) => supportedSymptomKeys.has(term))
  );

  const loadClinicalInformation = useCallback(async () => {
    if (!token || !patientId || !visitId) {
      setSymptoms([]);
      setSymptomsError("Symptoms require an authenticated patient and visit context.");
      setMedicalHistory([]);
      setVitals(null);
      setClinicalLoading(false);
      return;
    }

    setClinicalLoading(true);
    setClinicalError("");
    setSymptomsError("");
    const requests = await Promise.allSettled([
      apiRequest(`/api/clinical/visits/${encodeURIComponent(visitId)}/symptoms`, { accessToken: token }),
      assessmentSessionReady && assessmentId
        ? apiRequest(`/api/nurse/visits/${encodeURIComponent(visitId)}/vitals?assessment_session_id=${encodeURIComponent(assessmentId)}`, { accessToken: token })
        : Promise.resolve(null),
      apiRequest(`/api/clinical/patients/${encodeURIComponent(patientId)}/medical-history`, { accessToken: token }),
    ]);

    const errors = [];

    if (requests[0].status === "fulfilled") {
      try {
        setSymptoms(symptomsFromClinicalResponse(requests[0].value, { patientId, visitId }));
        setSymptomsError("");
      } catch (error) {
        setSymptoms([]);
        setSymptomsError(error.message || "Symptoms could not be loaded.");
      }
    } else {
      setSymptoms([]);
      setSymptomsError(requests[0].reason?.message || "Symptoms could not be loaded.");
    }

    if (!assessmentSessionReady || !assessmentId) {
      setVitals(null);
    } else if (requests[1].status === "fulfilled") {
      setVitals(latestVital(requests[1].value?.vital_signs));
    } else {
      setVitals(null);
      errors.push("Vital signs could not be loaded.");
    }

    if (requests[2].status === "fulfilled") {
      setMedicalHistory(Array.isArray(requests[2].value?.medical_history) ? requests[2].value.medical_history : []);
    } else {
      setMedicalHistory([]);
      errors.push(requests[2].reason?.message || "Medical history could not be loaded.");
    }

    setClinicalError(errors.join(" "));
    setClinicalLoading(false);
  }, [token, patientId, visitId, assessmentId, assessmentSessionReady]);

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
      setSavedTriage({ assessmentId, record: response?.assessment || null });
    } catch {
      // No saved completed assessment is a normal state. The draft evaluator
      // result is intentionally not used to select a triage colour.
      setSavedTriage(null);
    } finally {
      setTriageLoading(false);
    }
  }, [token, assessmentId]);

  const loadDraftTriage = useCallback(async () => {
    if (!observationsSaved || !token || !patientId || !visitId || !assessmentId) {
      draftTriageRequestRef.current += 1;
      setDraftTriage(null);
      setDraftTriageLoading(false);
      return;
    }

    const requestId = ++draftTriageRequestRef.current;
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
      if (requestId === draftTriageRequestRef.current) {
        setDraftTriage({
          contextKey: `${patientId}:${visitId}:${assessmentId}`,
          result: response?.triage_result || null,
        });
      }
    } catch (error) {
      if (requestId === draftTriageRequestRef.current) {
        const requestId = error?.data?.request_id;
        setDraftTriageError([
          error?.message || "Clinical triage evaluation could not be loaded.",
          requestId ? `Request ID: ${requestId}` : null,
        ].filter(Boolean).join(" "));
      }
    } finally {
      if (requestId === draftTriageRequestRef.current) setDraftTriageLoading(false);
    }
  }, [token, patientId, visitId, assessmentId, observationsSaved]);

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
      setPredictionError(formatPredictionError(error));
    } finally {
      setPredictionLoading(false);
    }
  }, [token, patientId, visitId, assessmentId, loadDoctorRecommendations]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadClinicalInformation();
      void loadSavedTriage();
      void loadSavedPrediction();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadClinicalInformation, loadSavedTriage, loadSavedPrediction]);

  useEffect(() => {
    if (!token) {
      setVocabularyLoading(false);
      setVocabularyError("Authentication is required to load model-supported symptoms.");
      return undefined;
    }
    let active = true;
    setVocabularyLoading(true);
    setVocabularyError("");
    apiRequest("/api/ml-demo/supported-symptoms", { accessToken: token })
      .then((response) => {
        if (!active) return;
        if (!response || !Array.isArray(response.symptoms)) {
          throw new Error("The model-supported symptom response was invalid.");
        }
        setSupportedSymptoms(response.symptoms.filter((name) => typeof name === "string" && name.trim()));
      })
      .catch((error) => {
        if (active) {
          setSupportedSymptoms([]);
          setVocabularyError(formatPredictionError(error));
        }
      })
      .finally(() => {
        if (active) setVocabularyLoading(false);
      });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!observationsSaved) {
      draftTriageRequestRef.current += 1;
      setDraftTriageLoading(false);
      return undefined;
    }
    const timerId = window.setTimeout(() => void loadDraftTriage(), 0);
    return () => window.clearTimeout(timerId);
  }, [loadDraftTriage, observationsSaved, observationRevision]);

  const generatePrediction = async () => {
    if (predictionRequestRef.current) return;
    if (!token || !patientId || !visitId || !assessmentId) {
      setPredictionError("Patient, visit and assessment session details are required.");
      return;
    }
    if (!supportedRecordedSymptoms.length) {
      setPredictionError("Select or record at least one symptom whose name matches the supported vocabulary shown in Symptom Assessment before generating a prediction.");
      return;
    }

    setPredictionLoading(true);
    predictionRequestRef.current = true;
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

      const candidates = Array.isArray(response?.prediction_output)
        ? response.prediction_output.filter((item) => typeof item?.condition === "string" && item.condition.trim())
        : [];
      if (
        !response?.saved_record?.id
        || !Array.isArray(response?.prediction_output)
        || candidates.length === 0
        || String(response?.patient_id || "") !== String(patientId)
        || String(response?.visit_id || "") !== String(visitId)
        || String(response?.assessment_session_id || response?.assessment_id || "") !== String(assessmentId || "")
      ) {
        throw new Error("The prediction API returned an incomplete or mismatched result. Refresh the assessment and retry.");
      }

      setPrediction({ ...response, prediction_output: candidates });
      await loadDoctorRecommendations(candidates);
    } catch (error) {
      setPrediction(null);
      setPredictionError(formatPredictionError(error));
    } finally {
      predictionRequestRef.current = false;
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



  const currentSavedTriage = savedTriage?.assessmentId === assessmentId
    ? savedTriage.record
    : null;
  const triageColour = triageColourFromSavedRecord(currentSavedTriage);
  const currentAssessmentKey = `${patientId}:${visitId}:${assessmentId}`;
  const currentDraftTriage = draftTriage?.contextKey === currentAssessmentKey
    ? draftTriage.result
    : null;
  const provisionalTriage = currentDraftTriage?.provisional_triage;
  return (
    <main className="nurse-prediction-page">
      {structuredObservationsSection}

      <section className="nurse-prediction-section">
        <SectionTitle number="04" icon={UserRound} title="Patient Details" />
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
        <SectionTitle number="05" icon={ClipboardList} title="Patient Clinical Information" />
        {clinicalError && <p className="nurse-prediction-inline-error">{clinicalError}</p>}
        {clinicalLoading ? <p className="nurse-prediction-muted">Loading clinical information...</p> : (
          <>
            <PatientClinicalInformation key={patientId} patientId={patientId} showTitle={false} />
            <div className="nurse-prediction-subsection">
              <h3>Symptoms</h3>
              {symptomsError ? (
                <p className="nurse-prediction-inline-error" role="alert">{symptomsError}</p>
              ) : symptoms.length ? (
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

      <section className="nurse-prediction-section" aria-label="Vital Signs">
        <SectionTitle number="06" icon={Activity} title="Vital Signs" />
        {clinicalLoading ? <p className="nurse-prediction-muted">Loading saved vital signs...</p> : vitals ? (
          <div className="nurse-prediction-vital-grid">
            {[
              ["Heart rate", "heart_rate", vitals.heart_rate, "bpm"],
              ["Respiratory rate", "respiratory_rate", vitals.respiratory_rate, "breaths/minute"],
              ["Temperature", "temperature", vitals.temperature, "°C"],
              ["Oxygen saturation", "oxygen_saturation", vitals.oxygen_saturation, "%"],
              ["Blood pressure", "blood_pressure", vitalDisplay(vitals, "blood_pressure"), "mmHg"],
              ["AVPU", "avpu", vitals.avpu, ""],
            ].map(([label, key, value, unit]) => (
              <article className="nurse-prediction-vital-item" key={label}>
                <span>{label}</span>
                <strong>{display(value)}{value !== null && value !== undefined && value !== "" && unit ? ` ${unit}` : ""}</strong>
                {formatTimestamp(vitals[`${key}_recorded_at`] || vitals[`${key}_timestamp`] || vitals.recorded_at || vitals.measured_at) && (
                  <small>{formatTimestamp(vitals[`${key}_recorded_at`] || vitals[`${key}_timestamp`] || vitals.recorded_at || vitals.measured_at)}</small>
                )}
              </article>
            ))}
          </div>
        ) : <p className="nurse-prediction-muted">No saved vital signs are available for this visit.</p>}
      </section>

      <section className="nurse-prediction-section">
        <SectionTitle number="07" icon={Activity} title="Disease Prediction" />
        {(predictionError || vocabularyError) && <p className="nurse-prediction-inline-error" role="alert">{predictionError || vocabularyError}</p>}
        {!prediction ? (
          <div className="nurse-prediction-generate">
            <button
              type="button"
              onClick={generatePrediction}
              disabled={predictionLoading || clinicalLoading || !assessmentSessionReady || vocabularyLoading || !supportedRecordedSymptoms.length || !supportedSymptoms.length}
            >
              {predictionLoading ? "Generating prediction..." : "Generate Disease Prediction"}
            </button>
            {vocabularyLoading && <p className="nurse-prediction-muted" role="status">Loading model-supported symptoms…</p>}
            {!vocabularyLoading && !vocabularyError && supportedSymptoms.length === 0 && (
              <p className="nurse-prediction-inline-error" role="alert">The active model did not provide a supported symptom vocabulary. Prediction is unavailable.</p>
            )}
            {!clinicalLoading && !assessmentSessionReady && <p className="nurse-prediction-muted" role="status">Waiting for this assessment session to finish loading.</p>}
            {!clinicalLoading && assessmentSessionReady && !vocabularyLoading && !vocabularyError && supportedSymptoms.length > 0 && activeSessionSymptoms.length > 0 && !supportedRecordedSymptoms.length && (
              <p className="nurse-prediction-muted" role="status">
                No recorded symptom matches the model-supported vocabulary. Choose an exact supported name in the existing Symptom Assessment form; unsupported symptoms remain recorded and are not mapped.
              </p>
            )}
            {predictionLoading && <p className="nurse-prediction-muted">Generating a prediction for this assessment…</p>}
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

      <section className="nurse-prediction-section nurse-prediction-section--clinical-triage">
        <div className="nurse-prediction-triage-title-row">
          <SectionTitle number="08" icon={ShieldAlert} title="Clinical Triage" />
          <button
            type="button"
            className="nurse-prediction-refresh"
            onClick={loadDraftTriage}
            disabled={!observationsSaved || draftTriageLoading || triageLoading}
          >
            <RefreshCw size={14} /> {draftTriageLoading ? "Processing..." : "Refresh Assessment"}
          </button>
        </div>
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
              Saved triage status: {triageColour.toUpperCase()} ({display(currentSavedTriage?.urgency_level)})
            </p>
          </>
        ) : (
          <div className="nurse-prediction-triage-content" aria-live="polite">
            {draftTriageError && <p className="nurse-prediction-inline-error" role="alert">{draftTriageError}</p>}
            {draftTriageLoading && <p className="nurse-prediction-triage-processing" role="status">Processing assessment…</p>}

            {!observationsSaved && <p className="nurse-prediction-muted">Save the current observations to refresh the provisional triage review.</p>}
            {observationsSaved && currentDraftTriage && (
              <ProvisionalTriageResult
                result={provisionalTriage}
                assessmentInputs={{
                  ...currentDraftTriage.assessment_inputs,
                  vital_signs: currentDraftTriage.assessment_inputs?.vital_signs ?? vitals,
                }}
              />
            )}
            {observationsSaved && !draftTriageLoading && !currentDraftTriage && !draftTriageError && <p className="nurse-prediction-muted">No assessment result is available yet.</p>}
          </div>
        )}
      </section>

      <section className="nurse-prediction-section">
        <SectionTitle number="09" icon={UserRound} title="Academic Demo Doctor Matching" />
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


