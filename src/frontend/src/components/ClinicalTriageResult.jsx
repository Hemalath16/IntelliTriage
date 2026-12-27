import "./ClinicalTriageResult.css";

function valueText(value, fallback = "Not recorded") {
  if (typeof value === "string" || typeof value === "number") {
    return String(value) || fallback;
  }
  if (value && typeof value === "object") {
    return valueText(value.summary || value.reason || value.text, fallback);
  }
  return fallback;
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString("en-IN");
}

function findingText(item) {
  if (typeof item === "string") return item;
  const name = item?.observation_name || item?.observation_code || item?.name || item?.rule_id || "Recorded finding";
  return item?.status ? `${name} (${item.status})` : name;
}

export default function ClinicalTriageResult({
  result = null,
  symptoms = [],
  status = "NOT_SAVED",
  loading = false,
  error = "",
  restrictedMessage = "Clinical details are available after the doctor accepts this referral.",
  noResultMessage = "No clinical triage result is recorded for this assessment.",
  showSymptoms = true,
  onRetry,
}) {
  if (loading) {
    return <section className="clinical-triage-result" aria-label="Clinical Triage Result" aria-busy="true">
      <h2>Clinical Triage Result</h2>
      <p role="status">Loading saved clinical triage result…</p>
    </section>;
  }

  if (status === "RESTRICTED") {
    return <section className="clinical-triage-result" aria-label="Clinical Triage Result">
      <h2>Clinical Triage Result</h2>
      <p role="status">{restrictedMessage}</p>
    </section>;
  }

  if (status === "UNAVAILABLE") {
    return <section className="clinical-triage-result" aria-label="Clinical Triage Result">
      <h2>Clinical Triage Result</h2>
      <p role="alert">{error || "The saved clinical triage result could not be loaded."}</p>
      {onRetry && <button type="button" onClick={onRetry}>Retry</button>}
    </section>;
  }

  if (!result || status === "NOT_SAVED") {
    return <section className="clinical-triage-result" aria-label="Clinical Triage Result">
      <h2>Clinical Triage Result</h2>
      <p role="status">{noResultMessage}</p>
      {onRetry && <button type="button" onClick={onRetry}>Refresh result</button>}
    </section>;
  }

  const resultStatus = [result.classification_status, result.clinical_approval_status]
    .filter(Boolean)
    .join(" - ") || result.evaluator_status;
  const findings = Array.isArray(result.important_findings)
    ? result.important_findings
    : [];
  const category = String(result.category || "").toUpperCase();
  const categoryClass = category === "REVIEW_REQUIRED" ? "review" : category.toLowerCase();

  return (
    <section className={`clinical-triage-result clinical-triage-result--${categoryClass}`} aria-label="Clinical Triage Result">
      <h2>Clinical Triage Result</h2>
      <div className="clinical-triage-result__summary">
        <div className="clinical-triage-result__category-block">
          <span>Triage category</span>
          <strong>{category || "Not recorded"}</strong>
        </div>
        <span className="clinical-triage-result__status">{valueText(resultStatus)}</span>
      </div>
      <div className="clinical-triage-result__reason">
        <span>Main reason</span>
        <p>{valueText(result.reason || result.explanation)}</p>
      </div>
      {showSymptoms && <div className="clinical-triage-result__group">
        <h3>Recorded symptoms</h3>
        {symptoms.length ? <ul className="clinical-triage-result__chips">
          {symptoms.map((symptom, index) => <li key={`${symptom.symptom_name || "symptom"}-${index}`}>
            <strong>{valueText(symptom.symptom_name, "Symptom")}</strong>
            <span>Severity: {valueText(symptom.severity)}</span>
            <span>Duration: {valueText(symptom.duration)}</span>
            {(symptom.onset || symptom.onset_date || symptom.onset_at)
              && <span>Onset: {symptom.onset || symptom.onset_date || symptom.onset_at}</span>}
          </li>)}
        </ul> : <p>No recorded symptoms available.</p>}
      </div>}
      <div className="clinical-triage-result__group">
        <h3>Important clinical findings</h3>
        {findings.length ? <ul className="clinical-triage-result__chips">
          {findings.map((item, index) => <li key={`${item?.observation_code || item?.observation_name || item?.rule_id || "finding"}-${index}`}>
            {findingText(item)}
          </li>)}
        </ul> : <p>No important findings recorded.</p>}
      </div>
      <div className="clinical-triage-result__date">
        <span>Assessment date and time</span>
        <strong>{formatDate(result.assessment_at || result.created_at)}</strong>
      </div>
    </section>
  );
}
