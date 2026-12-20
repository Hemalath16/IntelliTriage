import test from "node:test";
import assert from "node:assert/strict";
import React from "react";
import { readFile } from "node:fs/promises";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const disclaimer = "Academic demonstration – provisional WHO IITT result. Clinical supervisor approval pending. Not authorised for standalone clinical decision-making.";
const apiResponse = (category, resultOverrides = {}, inputOverrides = {}) => ({
  triage_result: {
    assessment_inputs: {
      patient: { pregnancy_status: "NOT_PREGNANT", ...inputOverrides.patient },
      symptoms: inputOverrides.symptoms || [],
      clinical_observations: inputOverrides.clinical_observations || [],
      vital_signs: {
        heart_rate: 138,
        respiratory_rate: 32,
        temperature: 39.2,
        oxygen_saturation: 91,
        systolic_bp: 112,
        diastolic_bp: 74,
        avpu: "V",
        recorded_at: "2026-12-20T10:12:00Z",
        ...inputOverrides.vital_signs,
      },
    },
    provisional_triage: {
      category,
      urgency_description: { RED: "Emergency", YELLOW: "Urgent", GREEN: "Routine" }[category],
      classification_status: "PROVISIONAL",
      reason: category === "GREEN"
        ? "Documented RED and YELLOW criteria were assessed absent and no high-risk findings were identified."
        : category === "REVIEW_REQUIRED"
          ? "Assessment inputs are incomplete or invalid; no category can be determined."
          : "One or more documented candidate criteria matched.",
      matched_rule_ids: ["RED", "YELLOW"].includes(category) ? [`${category}-CIR-001`] : [],
      matched_criteria: ["RED", "YELLOW"].includes(category) ? [{ rule_id: `${category}-CIR-001`, source_category: category, source_step: "Step 1", observation_name: "weak_fast_pulse", description: "Weak and fast pulse" }] : [],
      supporting_observations: ["RED", "YELLOW"].includes(category) ? [{ observation_name: "weak_fast_pulse", status: "YES", value: true }] : [],
      missing_observations: ["Respiratory rate"],
      high_risk_findings: [],
      clinical_approval_status: "PENDING",
      protocol_version: "Adult IITT demo 1.0",
      evaluated_at: "2026-12-20T10:00:00Z",
      disclaimer,
      ...resultOverrides,
    },
  },
});

async function withResult(callback) {
  const vite = await createServer({ configFile: "vite.config.js", server: { middlewareMode: true } });
  try {
    const { default: Result } = await vite.ssrLoadModule("/src/components/ProvisionalTriageResult.jsx");
    await callback(Result);
  } finally {
    await vite.close();
  }
}

function render(Result, response) {
  return renderToStaticMarkup(React.createElement(Result, {
    result: response.triage_result.provisional_triage,
    assessmentInputs: response.triage_result.assessment_inputs,
  }));
}

test("renders API RED, YELLOW, GREEN and REVIEW_REQUIRED with compact explanation and rule IDs", async () => {
  await withResult((Result) => {
    const cases = [
      ["RED", /RED/, /Emergency/],
      ["YELLOW", /YELLOW/, /Urgent/],
      ["GREEN", /GREEN/, /Routine/],
      ["REVIEW_REQUIRED", /REVIEW REQUIRED/, /Further review required/],
    ];
    for (const [category, label, urgency] of cases) {
      const response = apiResponse(category);
      const markup = render(Result, response);
      if (category === "REVIEW_REQUIRED") {
        assert.doesNotMatch(markup, /provisional-triage-card|REVIEW REQUIRED|Further review required|Backend explanation:/);
        assert.match(markup, /Why this result\?/);
        assert.match(markup, /PROVISIONAL/);
      } else {
        assert.match(markup, label);
        assert.match(markup, urgency);
      }
      assert.match(markup, /PROVISIONAL/);
      if (category !== "REVIEW_REQUIRED") assert.match(markup, /Weak and fast pulse|Documented RED and YELLOW criteria were assessed absent/);
      assert.equal((markup.match(/Matched rule IDs:/g) || []).length, ["RED", "YELLOW"].includes(category) ? 1 : 0);
      assert.equal((markup.match(/Academic demonstration – provisional WHO IITT result/g) || []).length, 1);
      assert.doesNotMatch(markup, /Assessment completeness|Protocol and evaluation|Clinical observations and supporting evidence|High-risk vital-sign review flags/);
      if (category === "REVIEW_REQUIRED") assert.doesNotMatch(markup, /GREEN|Routine/);
    }
  });
});

test("shows all six saved vital signs, concise timestamps and grey missing values", async () => {
  await withResult((Result) => {
    const response = apiResponse("REVIEW_REQUIRED");
    const markup = render(Result, response);
    for (const value of ["138 bpm", "32 breaths/minute", "39.2 °C", "91 %", "112/74 mmHg", "V", "2026"])
      assert.match(markup, new RegExp(value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
    assert.equal((markup.match(/provisional-triage-vital--/g) || []).length, 6);

    const incomplete = apiResponse("REVIEW_REQUIRED", {}, { vital_signs: { heart_rate: null, respiratory_rate: "invalid", temperature: null, oxygen_saturation: null, systolic_bp: null, diastolic_bp: null, avpu: "X" } });
    const incompleteMarkup = render(Result, incomplete);
    assert.match(incompleteMarkup, /Not recorded/);
    assert.equal((incompleteMarkup.match(/provisional-triage-vital--grey/g) || []).length, 6);
  });
});

test("uses documented vital status cutoffs without changing the overall result", async () => {
  await withResult((Result) => {
    const statusFor = (key, value, ruleId) => {
      const response = apiResponse("REVIEW_REQUIRED", {
        matched_rule_ids: ruleId ? [ruleId] : [],
        matched_criteria: ruleId ? [{ rule_id: ruleId, observation_name: key }] : [],
      }, { vital_signs: { heart_rate: 100, respiratory_rate: 20, temperature: 38.5, oxygen_saturation: 98, systolic_bp: 120, diastolic_bp: 80, avpu: "A", [key]: value } });
      return render(Result, response);
    };

    assert.match(statusFor("heart_rate", 49, "RED-CIR-004"), /provisional-triage-vital--red/);
    assert.match(statusFor("heart_rate", 151, "RED-CIR-004"), /provisional-triage-vital--red/);
    for (const rate of [55, 131]) assert.match(statusFor("heart_rate", rate), /provisional-triage-vital--yellow/);
    for (const rate of [60, 100, 130]) assert.match(statusFor("heart_rate", rate), /provisional-triage-vital--green/);
    for (const [key, values] of [
      ["respiratory_rate", [[9, "yellow"], [10, "green"], [30, "green"], [31, "yellow"]]],
      ["temperature", [[35.9, "yellow"], [36, "green"], [39, "green"], [39.1, "yellow"]]],
      ["oxygen_saturation", [[91, "yellow"], [92, "green"]]],
      ["avpu", [["V", "yellow"], ["A", "green"]]],
    ]) {
      for (const [value, level] of values) assert.match(statusFor(key, value), new RegExp(`provisional-triage-vital--${level}`));
    }
  });
});

test("keeps a RED overall result when each recorded vital has a green status", async () => {
  await withResult((Result) => {
    const response = apiResponse("RED", {
      reason: "Weak and fast pulse.",
      matched_rule_ids: ["RED-CIR-001"],
      matched_criteria: [{ rule_id: "RED-CIR-001", observation_name: "weak_fast_pulse", description: "Weak and fast pulse" }],
    }, {
      patient: { pregnancy_status: "PREGNANT" },
      vital_signs: { heart_rate: 100, respiratory_rate: 20, temperature: 38.5, oxygen_saturation: 98, systolic_bp: 120, diastolic_bp: 80, avpu: "A" },
    });
    const markup = render(Result, response);
    assert.match(markup, /provisional-triage-card--red/);
    assert.match(markup, /Weak and fast pulse\./);
    assert.equal((markup.match(/provisional-triage-vital--green/g) || []).length, 6);
    assert.equal((markup.match(/provisional-triage-vital--red/g) || []).length, 0);
  });
});

test("renders matched criteria and unresolved required items from the exact API result", async () => {
  await withResult((Result) => {
    const response = apiResponse("REVIEW_REQUIRED", {
      matched_rule_ids: ["YELLOW-AB-001"],
      matched_criteria: [{ rule_id: "YELLOW-AB-001", source_category: "YELLOW", observation_name: "mouth_swelling", description: "Swelling or mass of mouth, throat or neck", source_step: "Step 2" }],
      supporting_observations: [{ observation_name: "mouth_swelling", status: "YES", value: true }],
      reason: "Assessment remains incomplete.",
      unresolved_required_criteria: ["unresponsive", "capillary_refill_time"],
      missing_required_context: ["oxygen_saturation"],
    });
    const markup = render(Result, response);
    assert.match(markup, /Swelling or mass of mouth, throat or neck/);
    assert.match(markup, /YELLOW candidate/);
    assert.match(markup, /Rule ID: YELLOW-AB-001/);
    assert.match(markup, /Observation.*mouth_swelling/s);
    assert.match(markup, /Recorded status.*YES/s);
    assert.match(markup, /Source step.*Step 2/s);
    assert.doesNotMatch(markup, /Some required assessment information remains incomplete|Assessment remains incomplete\./);
    assert.doesNotMatch(markup, /Unresolved or missing assessment information|unresponsive: not assessed|oxygen_saturation: required context/);
  });
});

test("REVIEW_REQUIRED keeps RED candidates separate from the unresolved overall result", async () => {
  await withResult((Result) => {
    const response = apiResponse("REVIEW_REQUIRED", {
      matched_rule_ids: ["RED-GEN-001"],
      matched_criteria: [{ rule_id: "RED-GEN-001", source_category: "RED", observation_name: "unresponsive", description: "Unresponsive", source_step: "Step 1" }],
      supporting_observations: [{ observation_name: "unresponsive", status: "YES" }],
      unresolved_required_criteria: ["airway_obstruction"],
    });
    const markup = render(Result, response);
    assert.doesNotMatch(markup, /provisional-triage-card/);
    assert.match(markup, /provisional-triage-evidence__badge/);
    assert.match(markup, /Matched RED findings/);
    assert.match(markup, /RED candidate/);
    assert.match(markup, /Unresponsive/);
    assert.doesNotMatch(markup, /airway_obstruction: not assessed/);
    assert.doesNotMatch(markup, /GREEN|Routine/);
  });
});

test("uses the backend source_category rather than inferring category from rule ID", async () => {
  await withResult((Result) => {
    const response = apiResponse("REVIEW_REQUIRED", {
      matched_rule_ids: ["RED-CIR-999"],
      matched_criteria: [{ rule_id: "RED-CIR-999", source_category: "YELLOW", observation_name: "vomits_everything", description: "Vomits everything", source_step: "Step 2" }],
    });
    const markup = render(Result, response);
    assert.match(markup, /YELLOW candidate/);
    assert.match(markup, /Matched YELLOW findings/);
    assert.doesNotMatch(markup, /Matched RED findings[\s\S]*?RED candidate/);
  });
});

test("renders multiple RED and YELLOW matches with their own recorded observation evidence", async () => {
  await withResult((Result) => {
    const response = apiResponse("RED", {
      matched_rule_ids: ["RED-GEN-001", "YELLOW-CIR-001"],
      matched_criteria: [
        { rule_id: "RED-GEN-001", source_category: "RED", observation_name: "unresponsive", description: "Unresponsive", source_step: "Step 1" },
        { rule_id: "YELLOW-CIR-001", source_category: "YELLOW", observation_name: "vomits_everything", description: "Vomits everything", source_step: "Step 2" },
      ],
      supporting_observations: [
        { observation_name: "unresponsive", status: "YES", value: true },
        { observation_name: "vomits_everything", status: "YES", value: true },
      ],
    });
    const markup = render(Result, response);
    assert.match(markup, /provisional-triage-card--red/);
    assert.match(markup, /Matched RED findings[\s\S]*RED candidate[\s\S]*RED-GEN-001/);
    assert.match(markup, /Matched YELLOW findings[\s\S]*YELLOW candidate[\s\S]*YELLOW-CIR-001/);
    assert.equal((markup.match(/Recorded status<\/dt><dd>YES/g) || []).length, 2);
    assert.match(markup, /unresponsive/);
    assert.match(markup, /vomits_everything/);
  });
});

test("shows documented observations and symptoms as separate evidence sources", async () => {
  await withResult((Result) => {
    const response = apiResponse("YELLOW", {
      matched_criteria: [{ rule_id: "YELLOW-CIR-001", source_category: "YELLOW", observation_name: "vomits_everything", description: "Vomits everything", source_step: "Step 2" }],
      supporting_observations: [{ observation_name: "vomits_everything", status: "YES" }],
      high_risk_findings: [{ rule_id: "HRV-HEART_RATE", vital_sign: "heart_rate", value: 138, threshold: "HR >130", source_step: "Step 3" }],
    }, {
      symptoms: [{ symptom_name: "vomiting", description: "Patient reports vomiting" }],
      clinical_observations: [
        { observation_name: "vomits_everything", status: "YES", boolean_value: true },
        { observation_name: "stridor", status: "NOT_ASSESSED" },
      ],
    });
    const markup = render(Result, response);
    assert.match(markup, /Recorded symptoms/);
    assert.match(markup, /vomiting/);
    assert.match(markup, /Other documented clinical observations/);
    assert.match(markup, /stridor/);
    assert.match(markup, /NOT_ASSESSED/);
    assert.match(markup, /High-risk vital findings/);
    assert.match(markup, /HR &gt;130|HR &gt;130/);
    assert.match(markup, /vomits_everything/);
    assert.match(markup, /status.*YES/s);
  });
});

test("handles empty evidence arrays and missing optional assessment fields", async () => {
  await withResult((Result) => {
    const response = { triage_result: { provisional_triage: { category: "REVIEW_REQUIRED", classification_status: "PROVISIONAL" } } };
    const markup = render(Result, response);
    assert.match(markup, /Why this result\?/);
    assert.match(markup, /No matching items were returned/);
    assert.doesNotMatch(markup, /Unresolved or missing assessment information/);
    assert.match(markup, /Not recorded/);
    assert.match(markup, /PROVISIONAL/);
  });
});

test("keeps the panel compact, responsive and free of duplicated triage details", async () => {
  const css = await readFile("src/components/ProvisionalTriageResult.css", "utf8");
  assert.match(css, /grid-template-columns:\s*repeat\(3,\s*minmax\(0,\s*1fr\)\)/);
  assert.match(css, /@container triage-ui \(max-width: 720px\)/);
  assert.match(css, /@container triage-ui \(max-width: 380px\)/);
  assert.match(css, /provisional-triage-match--red/);
  assert.match(css, /provisional-triage-match--yellow/);
  assert.match(css, /grid-template-columns:\s*minmax\(105px,\s*0\.35fr\) minmax\(0,\s*1fr\)/);
  assert.match(css, /width:\s*100%/);
  assert.doesNotMatch(css, /transform:\s*scale\(/);

  const pageCss = await readFile("src/components/NursePredictionReadOnly.css", "utf8");
  assert.match(pageCss, /width:\s*100%/);
  assert.match(pageCss, /max-width:\s*none/);
  assert.doesNotMatch(pageCss, /\.nurse-prediction-clinical-review\s*\{/);
  const panel = await readFile("src/components/NurseMlPredictionPanel.jsx", "utf8");
  assert.match(panel, /nurse-prediction-triage-title-row/);
  assert.match(panel, /Refresh Assessment/);
  assert.doesNotMatch(panel, /No validated triage category available/);
  assert.doesNotMatch(panel, /draft ruleset:/);
  assert.doesNotMatch(panel, /Individual doctor approval/);
});
