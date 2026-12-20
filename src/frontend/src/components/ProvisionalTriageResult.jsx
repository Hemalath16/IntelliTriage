import "./ProvisionalTriageResult.css";

const DISCLAIMER = "Academic demonstration – provisional WHO IITT result. Clinical supervisor approval pending. Not authorised for standalone clinical decision-making.";
const CATEGORIES = {
  RED: { label: "RED", urgency: "Emergency", className: "red" },
  YELLOW: { label: "YELLOW", urgency: "Urgent", className: "yellow" },
  GREEN: { label: "GREEN", urgency: "Routine", className: "green" },
  REVIEW_REQUIRED: { label: "REVIEW REQUIRED", urgency: "Further review required", className: "review" },
};
const VITALS = [
  ["heart_rate", "Heart rate", "bpm"],
  ["respiratory_rate", "Respiratory rate", "breaths/minute"],
  ["temperature", "Temperature", "°C"],
  ["oxygen_saturation", "Oxygen saturation", "%"],
  ["blood_pressure", "Blood pressure", "mmHg"],
  ["avpu", "AVPU consciousness", ""],
];

function valueOr(value, fallback = "Not recorded") {
  return value === null || value === undefined || value === "" ? fallback : String(value);
}

function vitalValue(vitals, key) {
  if (key !== "blood_pressure") return vitals?.[key];
  const systolic = vitals?.systolic_bp ?? vitals?.systolic_blood_pressure;
  const diastolic = vitals?.diastolic_bp ?? vitals?.diastolic_blood_pressure;
  if (systolic == null && diastolic == null) return null;
  return `${valueOr(systolic, "—")}/${valueOr(diastolic, "—")}`;
}

function measurementTime(vitals, key) {
  return vitals?.[`${key}_recorded_at`]
    || vitals?.[`${key}_timestamp`]
    || vitals?.recorded_at
    || vitals?.measured_at;
}

function finiteValue(value) {
  if (value === null || value === undefined || value === "" || typeof value === "boolean") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function vitalReviewStatus(key, vitals, criteria, highRisk, pregnancyStatus, matchedRuleIds) {
  const value = vitalValue(vitals, key);
  const numeric = finiteValue(value);
  const pregnancy = String(pregnancyStatus || "").trim().toUpperCase();
  const ruleIds = new Set([...criteria.map((item) => item?.rule_id), ...matchedRuleIds]);
  const hasHighRiskFlag = highRisk.some((item) => item?.vital_sign === key);
  const status = (level, message) => ({ level, message });

  if (key === "heart_rate" && numeric !== null && (numeric < 50 || numeric > 150)) {
    return ruleIds.has("RED-CIR-004")
      ? status("red", "RED heart-rate criterion matched.")
      : status("grey", "RED-range value without a matching rule result.");
  }
  if (key === "blood_pressure") {
    const systolic = finiteValue(vitals?.systolic_bp ?? vitals?.systolic_blood_pressure);
    const diastolic = finiteValue(vitals?.diastolic_bp ?? vitals?.diastolic_blood_pressure);
    const pregnancyRedMatched = ruleIds.has("RED-PREG-008") || ruleIds.has("RED-PREG-009");
    const pregnancyRedValue = pregnancy === "PREGNANT"
      && ((systolic !== null && systolic >= 160) || (diastolic !== null && diastolic >= 110));
    if (pregnancyRedMatched) return status("red", "Pregnancy-related RED blood-pressure rule matched.");
    if (pregnancyRedValue) return status("grey", "RED-range value without a matching rule result.");
    if (systolic === null || diastolic === null) return status("grey", "Incomplete or unsupported measurement.");
    if (pregnancy === "PREGNANT") return status("green", "No configured pregnancy RED threshold crossed.");
    return status("grey", "No general blood-pressure threshold is configured.");
  }
  if (key === "avpu") {
    const avpu = typeof value === "string" ? value.trim().toUpperCase() : "";
    if (!["A", "V", "P", "U"].includes(avpu)) return status("grey", "Missing or unsupported measurement.");
    if (avpu !== "A" || hasHighRiskFlag) return status("yellow", "Non-A level requires review.");
    return status("green", "No configured high-risk threshold crossed.");
  }
  if (numeric === null) return status("grey", "Missing or unsupported measurement.");

  const highRiskThresholdCrossed = {
    heart_rate: numeric < 60 || numeric > 130,
    respiratory_rate: numeric < 10 || numeric > 30,
    temperature: numeric < 36 || numeric > 39,
    oxygen_saturation: numeric < 92,
  }[key];
  if (hasHighRiskFlag || highRiskThresholdCrossed) {
    return status("yellow", "Configured high-risk threshold crossed; review indicated.");
  }
  return status("green", "No configured high-risk threshold crossed.");
}

function formatMeasurementTime(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? null
    : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export default function ProvisionalTriageResult({ result, assessmentInputs }) {
  if (!result) return null;

  const details = CATEGORIES[result.category] || CATEGORIES.REVIEW_REQUIRED;
  const criteria = Array.isArray(result.matched_criteria) ? result.matched_criteria : [];
  const ruleIds = [...new Set([
    ...(Array.isArray(result.matched_rule_ids) ? result.matched_rule_ids : []),
    ...criteria.map((item) => item?.rule_id),
  ].filter((id) => typeof id === "string" && id.trim()))];
  const highRisk = Array.isArray(result.high_risk_findings) ? result.high_risk_findings : [];
  const unresolvedCriteria = Array.isArray(result.unresolved_required_criteria)
    ? result.unresolved_required_criteria
    : (Array.isArray(result.missing_observations) ? result.missing_observations : []);
  const missingContext = Array.isArray(result.missing_required_context)
    ? result.missing_required_context
    : [];
  const vitals = assessmentInputs?.vital_signs || {};
  const pregnancyStatus = assessmentInputs?.patient?.pregnancy_status;

  return (
    <div className="provisional-triage-result">
      <article className={`provisional-triage-card provisional-triage-card--${details.className}`} aria-label={`Provisional triage result: ${details.label}`}>
        <header className="provisional-triage-card__header">
          <div className="provisional-triage-card__headline">
            <strong className="provisional-triage-card__category">{details.label}</strong>
            <span className="provisional-triage-card__urgency">{details.urgency}</span>
          </div>
          <span className="provisional-triage-card__badge">PROVISIONAL</span>
        </header>
        <p className="provisional-triage-card__reason">{valueOr(result.reason, "No explanation was returned.")}</p>
        {ruleIds.length > 0 && <p className="provisional-triage-card__rule-ids"><b>Rule IDs:</b> {ruleIds.join(", ")}</p>}
        {criteria.length > 0 && (
          <ul className="provisional-triage-card__criteria" aria-label="Matched clinical criteria">
            {criteria.map((item, index) => (
              <li key={`${item?.rule_id || "candidate"}-${index}`}>
                <strong>{valueOr(item?.source_category, "Candidate")}</strong>
                {" — "}{valueOr(item?.description, valueOr(item?.observation_name, "Documented criterion"))}
              </li>
            ))}
          </ul>
        )}
        {result.category === "REVIEW_REQUIRED" && (unresolvedCriteria.length > 0 || missingContext.length > 0) && (
          <details className="provisional-triage-card__unresolved">
            <summary>Unresolved required assessment items ({unresolvedCriteria.length + missingContext.length})</summary>
            <ul>
              {unresolvedCriteria.map((item) => <li key={`observation-${item}`}>{item}: not assessed or unresolved</li>)}
              {missingContext.map((item) => <li key={`context-${item}`}>{item}: required context is missing or invalid</li>)}
            </ul>
          </details>
        )}
      </article>

      <div className="provisional-triage-vitals" aria-label="Patient vital signs">
        {VITALS.map(([key, label, unit]) => {
          const value = vitalValue(vitals, key);
          const timestamp = measurementTime(vitals, key);
          const status = vitalReviewStatus(key, vitals, criteria, highRisk, pregnancyStatus, ruleIds);
          const measuredAt = formatMeasurementTime(timestamp);
          return (
            <article className={`provisional-triage-vital provisional-triage-vital--${status.level}`} key={key}>
              <span className="provisional-triage-vital__name">{label}</span>
              <strong className="provisional-triage-vital__value">{value == null || value === "" ? "Not recorded" : `${value}${unit ? ` ${unit}` : ""}`}</strong>
              <span className="provisional-triage-vital__status"><b>{status.level.toUpperCase()}</b> · {status.message}</span>
              {timestamp && <small title={String(timestamp)}>Measured {measuredAt || valueOr(timestamp)}</small>}
            </article>
          );
        })}
      </div>

      <p className="provisional-triage-disclaimer">{DISCLAIMER}</p>
    </div>
  );
}
