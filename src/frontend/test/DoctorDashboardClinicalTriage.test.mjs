import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const dashboard = await readFile(
  new URL("../src/pages/dashboards/DoctorDashboard.jsx", import.meta.url),
  "utf8",
);
const review = await readFile(
  new URL("../src/pages/DoctorReview.jsx", import.meta.url),
  "utf8",
);
const component = await readFile(
  new URL("../src/components/ClinicalTriageResult.jsx", import.meta.url),
  "utf8",
);
const componentStyles = await readFile(
  new URL("../src/components/ClinicalTriageResult.css", import.meta.url),
  "utf8",
);
const styles = await readFile(
  new URL("../src/pages/dashboards/DoctorDashboard.css", import.meta.url),
  "utf8",
);

test("pending referral cards provide View and preserve accept and decline actions", () => {
  assert.match(dashboard, /className="doctor-action-view"/);
  assert.match(dashboard, /setViewAssignment\(assignment\)/);
  assert.match(dashboard, /doctor-action-accept/);
  assert.match(dashboard, /doctor-action-decline/);
});

test("pending referral modal loads its authorized summary and keeps retryable error states", () => {
  assert.match(dashboard, /Patient Clinical Overview/);
  assert.match(dashboard, /\/referral-summary/);
  assert.match(dashboard, /pendingSummaryState === "LOADING"/);
  assert.match(dashboard, /pendingSummaryState === "READY"/);
  assert.match(dashboard, /pendingSummary\?\.assignment_id === viewAssignment\.id/);
  assert.match(dashboard, /pendingSummaryState !== "AUTH_REQUIRED"/);
  assert.match(dashboard, /Recorded Symptoms/);
  assert.match(dashboard, /Vital Signs/);
  assert.match(dashboard, /noResultMessage="Triage result not available\."/);
  assert.match(dashboard, /setPendingSummary\(null\)/);
  assert.match(dashboard, /event\.key === "Escape"/);
  assert.match(dashboard, /event\.target === event\.currentTarget/);
  assert.match(dashboard, /document\.body\.style\.overflow = "hidden"/);
});

test("pending summary stays patient, visit and session scoped on the server", async () => {
  const backend = await readFile(
    new URL("../../backend/routes/doctor_clinical_review.py", import.meta.url),
    "utf8",
  );
  const route = backend.slice(backend.indexOf("def get_pending_referral_summary"), backend.indexOf("def get_assigned_clinical_record"));
  assert.match(route, /\.eq\("doctor_user_id", str\(user\.id\)\)/);
  assert.match(route, /assignment\.get\("assignment_status"\) != "REQUESTED"/);
  assert.match(route, /\.eq\("patient_id", patient_id\)/);
  assert.match(route, /\.eq\("visit_id", visit_id\)/);
  assert.match(route, /\.eq\("assessment_session_id", session_id\)/);
  assert.match(route, /"temperature, heart_rate, systolic_bp, diastolic_bp, "/);
});

test("accepted assignment details use the saved clinical triage trace", () => {
  assert.match(dashboard, /triageResult:\s*clinical\.triage_result_trace/);
  assert.match(dashboard, /<ClinicalTriageResult/);
  assert.match(dashboard, /status=\{data\.triageResultStatus\}/);
  assert.match(dashboard, /<DoctorReview key=\{reviewAssignmentId\}/);
  assert.match(component, /Severity: \{valueText\(symptom\.severity\)\}/);
  assert.match(component, /Duration: \{valueText\(symptom\.duration\)\}/);
});

test("Clinical Review places the same saved result before prediction feedback", () => {
  const observations = review.indexOf("Structured Clinical Observations");
  const triage = review.indexOf("<ClinicalTriageResult");
  const feedback = review.indexOf("<DoctorDiseasePredictionFeedback");
  assert.ok(observations >= 0 && observations < triage && triage < feedback);
  assert.match(review, /result=\{savedClinicalTriage\}/);
  assert.match(review, /symptoms=\{symptoms\}/);
});

test("triage retrieval errors and missing results have distinct messages", () => {
  assert.match(dashboard, /clinical\._loadError\s*\?\s*"UNAVAILABLE"/);
  assert.match(component, /status === "UNAVAILABLE"/);
  assert.match(component, /No clinical triage result is recorded for this assessment\./);
  assert.match(component, /RESTRICTED/);
  assert.match(component, /No recorded symptoms available\./);
});

test("saved triage result section remains compact and responsive", () => {
  assert.match(componentStyles, /\.clinical-triage-result\s*\{/);
  assert.match(componentStyles, /@media\s*\(max-width:\s*620px\)/);
  assert.match(styles, /\.doctor-overview-modal-backdrop\s*\{/);
});
