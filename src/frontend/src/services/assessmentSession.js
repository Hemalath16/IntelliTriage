export function createAssessmentSessionId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (character) => {
    const random = Math.floor(Math.random() * 16);
    return (character === "x" ? random : (random & 0x3) | 0x8).toString(16);
  });
}

export async function ensureAssessmentSession(apiRequest, accessToken, patientId, visitId, sessionId) {
  if (!patientId || !visitId || !sessionId) throw new Error("Patient, visit, and assessment session are required.");
  return apiRequest("/api/triage/assessment-sessions", {
    method: "POST",
    accessToken,
    body: {
      patient_id: patientId,
      visit_id: visitId,
      assessment_session_id: sessionId,
    },
  });
}
