import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import {
  BLOOD_GROUP_OPTIONS,
  calculateBmi,
  isCanonicalUuid,
  isPositiveMeasurement,
  patientMatchesVisit,
} from "../src/services/patientClinicalInformation.js";

const symptomsPage = await readFile(
  new URL("../src/pages/PatientSymptoms.jsx", import.meta.url),
  "utf8",
);
const component = await readFile(
  new URL("../src/components/PatientClinicalInformation.jsx", import.meta.url),
  "utf8",
);
const nursePanel = await readFile(
  new URL("../src/components/NurseMlPredictionPanel.jsx", import.meta.url),
  "utf8",
);
const doctorDashboard = await readFile(
  new URL("../src/pages/dashboards/DoctorDashboard.jsx", import.meta.url),
  "utf8",
);
const doctorReview = await readFile(
  new URL("../src/pages/DoctorReview.jsx", import.meta.url),
  "utf8",
);
const visitCreation = await readFile(
  new URL("../src/pages/VisitCreation.jsx", import.meta.url),
  "utf8",
);

test("symptom assessment places editable patient clinical information directly above symptoms", () => {
  const info = symptomsPage.indexOf("<PatientClinicalInformation");
  const symptoms = symptomsPage.indexOf("<h2>Record reported symptoms</h2>");
  assert.ok(info >= 0 && info < symptoms);
  assert.match(symptomsPage, /patientId=\{patientId\} editable/);
});

test("blood group choices distinguish Unknown from not recorded", () => {
  assert.deepEqual(BLOOD_GROUP_OPTIONS, ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"]);
  assert.match(component, /<option value="">Not recorded<\/option>/);
});

test("positive measurements accept decimals and reject zero, negative, and invalid values", () => {
  assert.equal(isPositiveMeasurement("164.5"), true);
  assert.equal(isPositiveMeasurement("52.25"), true);
  assert.equal(isPositiveMeasurement("0"), false);
  assert.equal(isPositiveMeasurement("-1"), false);
  assert.equal(isPositiveMeasurement("not a number"), false);
});

test("patient IDs must be canonical UUIDs and visit ownership must match", () => {
  const patientId = "46c98120-51ba-49a5-86fd-09ae83eb0521";
  assert.equal(isCanonicalUuid(patientId), true);
  assert.equal(isCanonicalUuid("46c98120-51ba-49a5-86fd-09ae83eb052"), false);
  assert.equal(patientMatchesVisit(patientId, patientId), true);
  assert.equal(patientMatchesVisit(patientId, "46c98120-51ba-49a5-86fd-09ae83eb0522"), false);
  assert.equal(patientMatchesVisit(patientId, null), true);
  assert.match(component, /if \(!validPatientId\)/);
});

test("symptom assessment refuses a visit whose patient ID differs from the selected patient", () => {
  assert.match(symptomsPage, /patientMatchesVisit\(patientId, visit\?\.patient_id\)/);
  assert.match(symptomsPage, /The selected patient ID does not match this visit/);
});

test("registered patient ID stays canonical through visit creation and symptom navigation", () => {
  assert.match(visitCreation, /patients\.find\(\(patient\) => String\(patient\.id\) === String\(selectedPatientId\)\)/);
  assert.match(visitCreation, /patient_id: selectedPatient\.id/);
  assert.match(visitCreation, /patient: selectedPatient,/);
  assert.match(visitCreation, /visit_id: visit\.id/);
  assert.match(symptomsPage, /const patientId = patient\?\.id \|\| ""/);
});

test("BMI is derived only when both measurements are valid", () => {
  assert.equal(calculateBmi(170, 68), 23.5);
  assert.equal(calculateBmi(0, 68), null);
  assert.equal(calculateBmi(170, ""), null);
  assert.match(component, /BMI <small>\(derived\)<\/small>/);
});

test("the patient-level information appears beside existing symptom views", () => {
  assert.match(nursePanel, /<PatientClinicalInformation key=\{patientId\} patientId=\{patientId\} showTitle=\{false\}/);
  assert.match(doctorDashboard, /pending-info-\$\{viewAssignment\.id\}/);
  assert.match(doctorDashboard, /accepted-info-\$\{assignment\.id\}/);
  assert.match(doctorReview, /doctor-review-info-\$\{patient\.id \|\| assignmentId\}/);
});

test("saved fields load and patch the existing patient row without clearing blank inputs", () => {
  assert.match(component, /clinical-information/);
  assert.match(component, /method: "PATCH"/);
  assert.match(component, /Object\.entries\(form\)\.filter\(\(\[, value\]\) => value !== ""/);
  assert.match(component, /setForm\(clinicalInformationValues\(next\)\)/);
});
