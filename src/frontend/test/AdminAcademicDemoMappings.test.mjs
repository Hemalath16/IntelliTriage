import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const page = await readFile(new URL("../src/pages/AdminAcademicDemoMappings.jsx", import.meta.url), "utf8");
const app = await readFile(new URL("../src/App.jsx", import.meta.url), "utf8");
const styles = await readFile(new URL("../src/pages/AdminAcademicDemoMappings.css", import.meta.url), "utf8");

test("back button navigates to the existing dashboard route", () => {
  assert.match(page, /Back to Dashboard/);
  assert.match(page, /navigate\("\/dashboard"\)/);
  assert.match(app, /<Route path="\/dashboard"/);
  assert.match(page, /<nav className="academic-demo-navigation"[\s\S]*?<\/nav>\s*<header/);
  assert.match(styles, /\.academic-demo-navigation \{ margin-bottom:/);
});

test("summary keeps only the two requested metric cards", () => {
  assert.match(page, /Model-supported diseases/);
  assert.match(page, /Conditions with active demo mappings/);
  assert.doesNotMatch(page, /Registered approved specialties|Known demo departments/);
});

test("academic warning remains without an icon", () => {
  assert.match(page, /not clinically validated/);
  assert.doesNotMatch(page, /AlertTriangle|academic-demo-admin-notice\s*>\s*<\w+\s+size=/);
});

test("doctor additional-case section and its frontend controls are removed", () => {
  assert.doesNotMatch(page, /Additional doctor-handled demo cases|Additional cases this doctor can handle|caseDrafts|caseConfirmations|removeDoctorCase|addDoctorCases|additional_demo_cases/);
  assert.doesNotMatch(styles, /academic-demo-extra-doctor|academic-demo-tags|academic-demo-tag/);
});

test("custom demo labels remain separately managed", () => {
  assert.match(page, /Custom academic demo disease label/);
  assert.match(page, /custom-demo-disease-labels/);
  assert.match(page, /not an ML prediction class/);
});

test("request errors remain visible and offer retry", () => {
  assert.match(page, /setError\(err\.message/);
  assert.match(page, /role="alert"[\s\S]*?>Retry<\/button>/);
  assert.match(page, /onClick=\{load\} disabled=\{loading\}/);
});
