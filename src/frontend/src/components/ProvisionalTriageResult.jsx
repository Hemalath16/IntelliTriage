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

function categoryOf(item) {
  const value = item?.source_category;
  return typeof value === "string" ? value.trim().toUpperCase() : "";
}

function observationValue(observation) {
  if (!observation || typeof observation !== "object") return null;
  return observation.value
    ?? observation.boolean_value
    ?? observation.numeric_value
    ?? observation.text_value
    ?? null;
}

function displayObservationValue(value, unit) {
  if (value === null || value === undefined || value === "") return null;
  return `${String(value)}${unit ? ` ${unit}` : ""}`;
}

function EvidenceRows({ title, rows, className = "" }) {
  return (
    <section className={`provisional-triage-evidence-group ${className}`.trim()}>
      <h4>{title}</h4>
      {rows.length ? (
        <ul>
          {rows.map((row, index) => <li key={`${row.key || row.name || title}-${index}`}>{row.content}</li>)}
        </ul>
      ) : <p className="provisional-triage-evidence-empty">No matching items were returned.</p>}
    </section>
  );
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
  const supportingObservations = Array.isArray(result.supporting_observations)
    ? result.supporting_observations.filter((item) => item && typeof item === "object")
    : [];
  const clinicalObservations = Array.isArray(assessmentInputs?.clinical_observations)
    ? assessmentInputs.clinical_observations.filter((item) => item && typeof item === "object")
    : [];
  const evidenceObservationMap = new Map();
  for (const item of [...supportingObservations, ...clinicalObservations]) {
    if (typeof item.observation_name !== "string") continue;
    const previous = evidenceObservationMap.get(item.observation_name) || {};
    evidenceObservationMap.set(item.observation_name, { ...previous, ...item });
  }
  const evidenceObservations = [...evidenceObservationMap.values()];
  const symptoms = Array.isArray(assessmentInputs?.symptoms) ? assessmentInputs.symptoms : [];
  const vitals = assessmentInputs?.vital_signs || {};
  const pregnancyStatus = assessmentInputs?.patient?.pregnancy_status;
  const redCriteria = criteria.filter((item) => categoryOf(item) === "RED");
  const yellowCriteria = criteria.filter((item) => categoryOf(item) === "YELLOW");
  const otherCriteria = criteria.filter((item) => !["RED", "YELLOW"].includes(categoryOf(item)));
  const matchedObservationNames = new Set(criteria
    .map((item) => item?.observation_name)
    .filter((name) => typeof name === "string"));
  const additionalObservations = evidenceObservations.filter(
    (item) => !matchedObservationNames.has(item.observation_name)
  );
  const formatMatchedCriterion = (item, index) => {
    const matchedObservation = supportingObservations.find(
      (row) => row.observation_name === item?.observation_name
    ) || evidenceObservations.find(
      (row) => row.observation_name === item?.observation_name
    );
    const status = item?.recorded_status ?? item?.status ?? matchedObservation?.status;
    const recordedValue = item?.recorded_value ?? observationValue(matchedObservation);
    const recordedUnit = item?.unit ?? matchedObservation?.unit;
    const category = categoryOf(item);
    const categoryLabel = category || "Category not supplied";
    return {
      key: `${item?.rule_id || "candidate"}-${index}`,
      name: item?.observation_name,
      content: (
        <article className={`provisional-triage-match provisional-triage-match--${category === "RED" ? "red" : category === "YELLOW" ? "yellow" : "neutral"}`}>
          <header>
            <span className="provisional-triage-match__category">{categoryLabel} candidate</span>
            <strong className="provisional-triage-match__rule">Rule ID: {valueOr(item?.rule_id)}</strong>
          </header>
          <dl>
            <div><dt>Observation</dt><dd>{valueOr(item?.observation_name)}</dd></div>
            <div><dt>Description</dt><dd>{valueOr(item?.description)}</dd></div>
            {item?.source_step && <div><dt>Source step</dt><dd>{item.source_step}</dd></div>}
            {status !== null && status !== undefined && status !== "" && <div><dt>Recorded status</dt><dd>{String(status)}</dd></div>}
            {displayObservationValue(recordedValue, recordedUnit) !== null && <div><dt>Recorded value</dt><dd>{displayObservationValue(recordedValue, recordedUnit)}</dd></div>}
          </dl>
        </article>
      ),
    };
  };
  const formatObservation = (item, index, kind) => {
    const value = displayObservationValue(observationValue(item), item?.unit);
    const status = item?.status;
    return {
      key: item?.observation_name || item?.symptom_name || kind,
      name: item?.observation_name || item?.symptom_name,
      content: (
        <article className="provisional-triage-evidence-row">
          <strong>{valueOr(item?.observation_name || item?.symptom_name, `${kind} ${index + 1}`)}</strong>
          {item?.description && <span>{item.description}</span>}
          {status !== null && status !== undefined && status !== "" && <span>Recorded status: {String(status)}</span>}
          {value !== null && <span>Recorded value: {value}</span>}
          {kind === "Symptom" && item?.duration && <span>Reported duration: {item.duration}</span>}
          {kind === "Symptom" && item?.severity && <span>Reported severity: {item.severity}</span>}
          {kind === "Symptom" && item?.onset_date && <span>Reported onset: {valueOr(item.onset_date)}</span>}
          {item?.notes && <span>Note: {item.notes}</span>}
          {item?.recorded_at && <small>Recorded {formatMeasurementTime(item.recorded_at) || String(item.recorded_at)}</small>}
        </article>
      ),
    };
  };
  const highRiskRows = highRisk.map((item) => ({
    key: item?.rule_id || item?.vital_sign || "high-risk",
    name: item?.vital_sign,
    content: (
      <article className="provisional-triage-evidence-row">
        <strong>{valueOr(item?.vital_sign, "High-risk finding")}</strong>
        {item?.value !== null && item?.value !== undefined && <span>Recorded value: {String(item.value)}</span>}
        {item?.threshold && <span>Returned threshold: {item.threshold}</span>}
        {item?.rule_id && <span>Rule ID: {item.rule_id}</span>}
        {item?.source_step && <span>Source step: {item.source_step}</span>}
      </article>
    ),
  }));
  const overallExplanation = result.category === "REVIEW_REQUIRED"
    ? "Some required assessment information remains incomplete. Further review is required before a category can be determined."
    : result.category === "GREEN"
      ? "Required RED and YELLOW criteria were assessed absent and no configured high-risk findings were identified."
      : result.reason || `The backend returned a provisional ${details.label} result.`;

  return (
    <div className="provisional-triage-result">
      {result.category !== "REVIEW_REQUIRED" && (
        <article className={`provisional-triage-card provisional-triage-card--${details.className}`} aria-label={`Provisional triage result: ${details.label}`}>
          <header className="provisional-triage-card__header">
            <div className="provisional-triage-card__headline">
              <strong className="provisional-triage-card__category">{details.label}</strong>
              <span className="provisional-triage-card__urgency">{details.urgency}</span>
            </div>
            <span className="provisional-triage-card__badge">PROVISIONAL</span>
          </header>
          <p className="provisional-triage-card__reason">{overallExplanation}</p>
          {result.reason && result.reason !== overallExplanation && <p className="provisional-triage-card__backend-reason">Backend explanation: {result.reason}</p>}
        </article>
      )}

      <section className="provisional-triage-evidence" aria-labelledby="provisional-triage-evidence-title">
        <header className="provisional-triage-evidence__header">
          <h3 id="provisional-triage-evidence-title">Why this result?</h3>
          {result.category === "REVIEW_REQUIRED" && <span className="provisional-triage-evidence__badge">PROVISIONAL</span>}
        </header>
        {ruleIds.length > 0 && <p className="provisional-triage-evidence__rule-ids"><b>Matched rule IDs:</b> {ruleIds.join(", ")}</p>}
        <EvidenceRows title="Matched RED findings" rows={redCriteria.map(formatMatchedCriterion)} className="provisional-triage-evidence-group--red" />
        <EvidenceRows title="Matched YELLOW findings" rows={yellowCriteria.map(formatMatchedCriterion)} className="provisional-triage-evidence-group--yellow" />
        {otherCriteria.length > 0 && <EvidenceRows title="Other matched criteria returned by the backend" rows={otherCriteria.map(formatMatchedCriterion)} />}
        <EvidenceRows title="Other documented clinical observations" rows={additionalObservations.map((item, index) => formatObservation(item, index, "Observation"))} />
        <EvidenceRows title="Recorded symptoms" rows={symptoms.map((item, index) => formatObservation(item, index, "Symptom"))} />
        <EvidenceRows title="High-risk vital findings" rows={highRiskRows} className="provisional-triage-evidence-group--yellow" />
      </section>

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
