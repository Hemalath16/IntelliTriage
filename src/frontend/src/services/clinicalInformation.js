export function symptomsFromClinicalResponse(
  response,
  { patientId, visitId },
) {
  if (!Array.isArray(response?.symptoms)) {
    throw new Error("The symptoms API returned an invalid response.");
  }

  if (response.symptoms.some((item) => (
    !item
    || typeof item.symptom_name !== "string"
    || typeof item.visit_id !== "string"
  ))) {
    throw new Error("The symptoms API returned an incomplete symptom record.");
  }

  return response.symptoms.filter((item) => {
    if (String(item.visit_id) !== String(visitId || "")) {
      return false;
    }

    if (item.patient_id && String(item.patient_id) !== String(patientId || "")) {
      return false;
    }

    return true;
  });
}

export function symptomsForAssessmentSession(symptoms, assessmentSessionId) {
  if (!assessmentSessionId || !Array.isArray(symptoms)) return [];
  return symptoms.filter((item) => (
    String(item?.assessment_session_id || "") === String(assessmentSessionId)
  ));
}
