import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const panel = await readFile(
  new URL("../src/components/NurseMlPredictionPanel.jsx", import.meta.url),
  "utf8",
);

test("prediction panel posts the established patient, visit and assessment request", () => {
  assert.match(panel, /apiRequest\("\/api\/ml-demo\/predict",\s*\{\s*method:\s*"POST"/);
  assert.match(panel, /patient_id:\s*patientId/);
  assert.match(panel, /visit_id:\s*visitId/);
  assert.match(panel, /assessment_id:\s*assessmentId\s*\|\|\s*null/);
  assert.match(panel, /assessment_session_id:\s*assessmentId\s*\|\|\s*null/);
});

test("prediction requests are guarded, loading is visible, and results are validated", () => {
  assert.match(panel, /if \(predictionRequestRef\.current\) return/);
  assert.match(panel, /predictionRequestRef\.current = true/);
  assert.match(panel, /predictionRequestRef\.current = false/);
  assert.match(panel, /Generating prediction\.\.\./);
  assert.match(panel, /!response\?\.saved_record\?\.id/);
  assert.match(panel, /candidates\.length === 0/);
});

test("network, authentication, request validation and service errors are distinguished", () => {
  assert.match(panel, /Cannot reach the IntelliTriage API/);
  assert.match(panel, /Authentication failed or clinical staff access/);
  assert.match(panel, /INSUFFICIENT_OR_UNMAPPED_SYMPTOMS/);
  assert.match(panel, /The prediction request is invalid/);
  assert.match(panel, /The prediction service could not complete/);
});

test("prediction and vocabulary failures share one rendered alert", () => {
  assert.equal((panel.match(/predictionError \|\| vocabularyError\) && <p/g) || []).length, 1);
  assert.doesNotMatch(panel, /setPredictionError\(error\.message/);
});

test("saved comma-separated symptom records match only exact supported terms", () => {
  assert.match(panel, /\.split\(\/\[,;\]\/\)/);
  assert.match(panel, /normalizeRecordedSymptomTerms\(item\?\.symptom_name\)/);
  assert.match(panel, /\.some\(\(term\) => supportedSymptomKeys\.has\(term\)\)/);
});

test("clinical records stay visible while assessment session resolution is incomplete", () => {
  assert.match(panel, /symptomsForAssessmentSession\(symptoms, assessmentSessionReady \? assessmentId : ""\)/);
  assert.match(panel, /setSymptomsError\(requests\[0\]\.reason\?\.message/);
  assert.match(panel, /symptomsError \? \(/);
  assert.match(panel, /No symptoms recorded\./);
  assert.match(panel, /activeSessionSymptoms\.filter/);
});
