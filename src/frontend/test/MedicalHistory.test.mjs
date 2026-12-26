import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const dashboard = await readFile(
  new URL("../src/pages/dashboards/NurseDashboard.jsx", import.meta.url),
  "utf8",
);
const review = await readFile(
  new URL("../src/pages/VisitMedicalHistory.jsx", import.meta.url),
  "utf8",
);
const form = await readFile(
  new URL("../src/pages/MedicalHistory.jsx", import.meta.url),
  "utf8",
);

test("Add documented medical history leaves the review section for the form route", () => {
  assert.match(review, /navigate\("\/medical-history",\s*\{\s*state:\s*\{\s*patient,\s*visit_id:\s*visitId,\s*visit\s*\}\s*\}\)/);
  assert.doesNotMatch(dashboard, /"\/medical-history":\s*"Medical History"/);
  assert.match(dashboard, /else navigate\(path, options\)/);
  assert.match(dashboard, /<VisitMedicalHistory key=/);
});

test("Medical History form imports its React hooks and posts the selected patient", () => {
  assert.match(form, /import \{[^}]*useCallback[^}]*useEffect[^}]*useMemo[^}]*useState[^}]*\} from "react"/s);
  assert.match(form, /apiRequest\("\/api\/clinical\/medical-history",\s*\{\s*method:\s*"POST"/);
  assert.match(form, /patient_id:\s*patient\.id/);
  assert.match(form, /accessToken:\s*token/);
});

test("medical history form validates required data, blocks while saving, and refreshes saved records", () => {
  assert.match(form, /if \(!form\.condition_name\.trim\(\)\)/);
  assert.match(form, /disabled=\{busy \|\| !patient\?\.id\}/);
  assert.match(form, /await loadHistory\(\)/);
  assert.match(form, /visitId\s*\?\s*navigate\("\/visit-medical-history"/);
});
