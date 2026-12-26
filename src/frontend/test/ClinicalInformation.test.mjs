import assert from "node:assert/strict";
import test from "node:test";
import {
  symptomsForAssessmentSession,
  symptomsFromClinicalResponse,
} from "../src/services/clinicalInformation.js";

const patientId = "patient-a";
const visitId = "visit-a";
const sessionId = "session-a";

const symptom = (symptomName, overrides = {}) => ({
  symptom_name: symptomName,
  patient_id: patientId,
  visit_id: visitId,
  assessment_session_id: sessionId,
  ...overrides,
});

test("clinical information includes Breathlessness and multiple saved symptoms", () => {
  const records = symptomsFromClinicalResponse(
    { symptoms: [symptom("Breathlessness"), symptom("Cough")] },
    { patientId, visitId, assessmentSessionId: sessionId, assessmentSessionReady: true },
  );
  assert.deepEqual(records.map((record) => record.symptom_name), ["Breathlessness", "Cough"]);
});

test("a genuine empty response returns an empty list", () => {
  assert.deepEqual(
    symptomsFromClinicalResponse(
      { symptoms: [] },
      { patientId, visitId, assessmentSessionId: sessionId, assessmentSessionReady: true },
    ),
    [],
  );
});

test("display records are isolated to the selected patient and visit", () => {
  const rows = [
    symptom("Current symptom"),
    symptom("Other patient", { patient_id: "patient-b" }),
    symptom("Other visit", { visit_id: "visit-b" }),
    symptom("Other session", { assessment_session_id: "session-b" }),
  ];
  const displayRecords = symptomsFromClinicalResponse({ symptoms: rows }, { patientId, visitId });
  assert.deepEqual(displayRecords.map((record) => record.symptom_name), ["Current symptom", "Other session"]);
  assert.deepEqual(
    symptomsForAssessmentSession(displayRecords, sessionId).map((record) => record.symptom_name),
    ["Current symptom"],
  );
});

test("visit-scoped symptoms remain displayable while session resolution is pending", () => {
  const records = symptomsFromClinicalResponse(
    { symptoms: [symptom("Breathlessness"), symptom("Other visit", { visit_id: "visit-b" })] },
    { patientId, visitId },
  );
  assert.deepEqual(records.map((record) => record.symptom_name), ["Breathlessness"]);
  assert.deepEqual(symptomsForAssessmentSession(records, ""), []);
});

test("malformed API responses throw instead of appearing as an empty result", () => {
  assert.throws(
    () => symptomsFromClinicalResponse({}, { patientId, visitId, assessmentSessionId: sessionId, assessmentSessionReady: true }),
    /invalid response/,
  );
  assert.throws(
    () => symptomsFromClinicalResponse(
      { symptoms: [{ symptom_name: "Breathlessness" }] },
      { patientId, visitId, assessmentSessionId: sessionId, assessmentSessionReady: true },
    ),
    /incomplete symptom record/,
  );
});
