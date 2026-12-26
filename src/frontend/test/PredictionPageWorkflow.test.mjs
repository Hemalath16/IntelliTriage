import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const frontendRoot = new URL("../src/", import.meta.url);
const pageSource = await readFile(new URL("pages/SymptomAssessment.jsx", frontendRoot), "utf8");
const panelSource = await readFile(new URL("components/NurseMlPredictionPanel.jsx", frontendRoot), "utf8");

test("prediction workflow is composed in the requested DOM order", () => {
  const pageOrder = [
    "<h1>Clinical Assessment & Disease Prediction</h1>",
    "<h2>Patient and visit</h2>",
    "<NurseMlPredictionPanel",
  ];
  assert.deepEqual(pageOrder.map((marker) => pageSource.indexOf(marker)), [...pageOrder.map((marker) => pageSource.indexOf(marker))].sort((a, b) => a - b));

  const panelOrder = [
    "{structuredObservationsSection}",
    'title="Patient Details"',
    'title="Patient Clinical Information"',
    'title="Vital Signs"',
    'title="Disease Prediction"',
    'title="Clinical Triage"',
    'title="Academic Demo Doctor Matching"',
  ];
  const positions = panelOrder.map((marker) => panelSource.indexOf(marker));
  assert.ok(positions.every((position) => position >= 0), "all workflow sections are present");
  assert.deepEqual(positions, [...positions].sort((a, b) => a - b));
});

test("triage evaluation is gated on saved observations and current patient session", () => {
  assert.match(panelSource, /if \(!observationsSaved \|\| !token \|\| !patientId \|\| !visitId \|\| !assessmentId\)/);
  assert.match(pageSource, /sessionResolved && selectedPatient && visitId/);
  assert.match(pageSource, /key=\{`\$\{patientId\}-\$\{visitId\}-\$\{assessmentId\}`\}/);
  assert.match(panelSource, /disabled=\{!observationsSaved \|\| draftTriageLoading \|\| triageLoading\}/);
});

test("saved-record evaluation sends the current context and reads the API response shape", () => {
  assert.match(panelSource, /apiRequest\("\/api\/triage\/evaluate-from-records"/);
  assert.match(panelSource, /patient_id:\s*patientId,\s*visit_id:\s*visitId,\s*assessment_id:\s*assessmentId/s);
  assert.match(panelSource, /setDraftTriage\(\{\s*contextKey:\s*`\$\{patientId\}:\$\{visitId\}:\$\{assessmentId\}`/);
  assert.match(panelSource, /draftTriage\?\.contextKey === currentAssessmentKey/);
  assert.match(panelSource, /const provisionalTriage = currentDraftTriage\?\.provisional_triage/);
  assert.match(panelSource, /<ProvisionalTriageResult\s+result=\{provisionalTriage\}/);
  assert.match(panelSource, /apiRequest\(`\/api\/nurse\/visits\/\$\{encodeURIComponent\(visitId\)\}\/vitals\?assessment_session_id=/);
  assert.match(panelSource, /requests\[1\]\.value\?\.vital_signs/);
  assert.match(panelSource, /apiRequest\(`\/api\/clinical\/visits\/\$\{encodeURIComponent\(visitId\)\}\/symptoms`/);
  assert.match(panelSource, /symptomsFromClinicalResponse\(requests\[0\]\.value/);
  assert.match(panelSource, /symptomsForAssessmentSession\(symptoms, assessmentSessionReady \? assessmentId : ""\)/);
  assert.match(panelSource, /vitals\?assessment_session_id=\$\{encodeURIComponent\(assessmentId\)\}/);
  assert.match(panelSource, /if \(!assessmentSessionReady \|\| !assessmentId\)/);
});

test("provisional result remains visible during same-session refresh but is hidden for a different session", () => {
  assert.match(panelSource, /const currentDraftTriage = draftTriage\?\.contextKey === currentAssessmentKey/);
  assert.match(panelSource, /observationsSaved && currentDraftTriage &&/);
  assert.match(panelSource, /savedTriage\?\.assessmentId === assessmentId/);
  assert.match(panelSource, /const currentSavedTriage =/);
});

test("assessment-history navigation restores observations scoped to the supplied session", () => {
  assert.match(pageSource, /\/api\/nurse\/visits\/\$\{encodeURIComponent\(visitId\)\}\/observations\?assessment_id=\$\{encodeURIComponent\(assessmentId\)\}/);
  assert.match(pageSource, /setSavedObservationCount\(savedObservations\.length\)/);
  assert.match(pageSource, /setObservationsSaved\(savedObservations\.length > 0\)/);
  assert.match(pageSource, /response\?\.assessment_id.*assessmentId/s);
  assert.match(pageSource, /item\.assessment_id.*assessmentId/s);
  assert.match(pageSource, /assessmentId !== routeAssessmentId/);
  assert.match(pageSource, /assessmentSessionReady=\{sessionRegistered\}/);
});

test("route session IDs are verified against the current visit before the prediction panel treats them as ready", () => {
  assert.match(pageSource, /const \[sessionRegistered, setSessionRegistered\] = useState\(false\)/);
  assert.match(pageSource, /const \[sessionResolved, setSessionResolved\] = useState\(false\)/);
  assert.match(pageSource, /\/api\/triage\/assessment-sessions\/latest\?patient_id=/);
  assert.match(pageSource, /assessmentSessionReady=\{sessionRegistered\}/);
  assert.doesNotMatch(pageSource, /if \(\(workflowState\.assessment_session_id \|\| workflowState\.assessment_id\).*return undefined/s);
});

test("symptoms and vital signs keep the same assessment session through the visit workflow", async () => {
  const symptoms = await readFile(new URL("pages/PatientSymptoms.jsx", frontendRoot), "utf8");
  const vitals = await readFile(new URL("pages/VitalSigns.jsx", frontendRoot), "utf8");
  const history = await readFile(new URL("pages/VisitMedicalHistory.jsx", frontendRoot), "utf8");
  const visitCreation = await readFile(new URL("pages/VisitCreation.jsx", frontendRoot), "utf8");
  assert.match(visitCreation, /assessment_session_id:\s*createAssessmentSessionId\(\)/);
  assert.match(symptoms, /assessment_session_id:\s*assessmentSessionId/);
  assert.match(symptoms, /symptoms\?assessment_session_id=\$\{encodeURIComponent\(assessmentSessionId\)\}/);
  assert.match(symptoms, /"\/vital-signs",\s*\{\s*state:\s*\{[^}]*assessment_session_id:\s*assessmentSessionId/s);
  assert.match(vitals, /body\.assessment_session_id = assessmentSessionId/);
  assert.match(vitals, /assessment_session_id:\s*assessmentSessionId/);
  assert.match(history, /assessment_session_id:\s*assessmentSessionId/);
  assert.match(pageSource, /workflowState\.assessment_session_id \|\| workflowState\.assessment_id/);
});

test("the page width follows the dashboard content area without a centered max-width", async () => {
  const css = await readFile(new URL("components/NursePredictionReadOnly.css", frontendRoot), "utf8");
  const pageRule = css.match(/\.nurse-prediction-page\s*\{([^}]+)\}/)?.[1] || "";
  assert.match(pageRule, /width:\s*100%/);
  assert.match(pageRule, /max-width:\s*none/);
  assert.doesNotMatch(pageRule, /transform\s*:/);
});
