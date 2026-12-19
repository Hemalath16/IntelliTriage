# IntelliTriage triage evaluation contract

## Purpose and release state

This contract describes the current Flask interface. Adult WHO IITT logic is in draft/shadow review mode. Clinical approval and release evidence are pending, so an evaluation may return candidate findings for review but must not assign urgency or produce a final classification. Disease prediction is a separate workflow and is not an input to urgency assignment.

The API may report that required data are complete while clinical classification remains pending. `is_complete` describes input completeness only; it does not mean triage classification is completed or approved.

## Identifier meanings

| Identifier | Meaning | Current API use |
|---|---|---|
| `patient_id` | UUID of the patient record | Identifies the patient whose information is evaluated |
| `visit_id` | UUID of one patient visit | Must belong to `patient_id`; scopes symptoms and vital signs |
| `assessment_id` | UUID of the assessment session in the current schema and routes | Stable session key; scopes clinical observations and reuses the same UUID as `triage_assessments.id` if a final result is ever saved |
| `assessment_session_id` | Descriptive alias used in some frontend/session code | Do not send in place of `assessment_id` unless an endpoint explicitly supports it |
| `prediction_result_id` | ID of a separately saved disease-prediction result | Never determines triage urgency |
| `assignment_id` | ID of a doctor assignment | Separate routing record; does not identify the assessment |

The current triage API uses `assessment_id`. A future API migration to `assessment_session_id` must be versioned or accept both explicitly; identifiers must not be silently interchanged.

## Current evaluation endpoints

### `POST /api/triage/evaluate`

Accepts a nurse/doctor authenticated JSON request with `patient`, `symptoms`, `vital_signs`, and optional `clinical_observations`. This endpoint evaluates supplied data and does not save a final assessment.

### `POST /api/triage/evaluate-from-records`

Accepts:

```json
{
  "patient_id": "UUID",
  "visit_id": "UUID",
  "assessment_id": "UUID"
}
```

The backend verifies identifiers, patient/visit linkage, and observation scope, then loads saved symptoms, latest vital signs, and the assessment's observation history. Conflicting latest observations are represented as `UNKNOWN` and returned for review.

Successful response shape:

```json
{
  "message": "Patient assessment records processed successfully",
  "patient_id": "UUID",
  "visit_id": "UUID",
  "triage_result": {
    "evaluation_status": "awaiting_clinical_rules",
    "is_complete": true,
    "urgency_level": null,
    "possible_conditions": [],
    "red_flags": [],
    "missing_information": [],
    "clinical_observations": [],
    "requires_clinician_review": true,
    "explanation": {
      "summary": "Clinical classification is pending.",
      "clinical_rule_explanation": "No approved clinical classification was performed."
    },
    "evaluated_at": "ISO-8601 timestamp",
    "clinical_rule_review": {},
    "clinical_observation_history": {
      "visit_id": "UUID",
      "assessment_id": "UUID",
      "history_record_count": 0,
      "current_observation_count": 0,
      "conflicting_observations": []
    }
  }
}
```

The example illustrates the current pending state; actual missing information, draft review details, and observation-history counts depend on the saved records. `evaluation_status` can identify invalid input, incomplete information, an engine error, or `awaiting_clinical_rules`. A complete input assessment can therefore have `is_complete: true` and `evaluation_status: "awaiting_clinical_rules"` simultaneously.

### Result field rules

- `urgency_level` remains `null` while classification is not approved and enabled.
- `red_flags` and `possible_conditions` are not final outputs of this draft evaluator; disease prediction candidates belong to the separate prediction API.
- `missing_information` describes unavailable or invalid inputs. Unrecorded observations are not converted to `NO`.
- `clinical_rule_review` contains draft candidate/traceability material and is not a classification.
- `clinical_observation_history.conflicting_observations` identifies conflicts for clinician review.
- `evaluated_at` is an evaluation timestamp, not a clinical approval timestamp.

## Persistence and retrieval

`POST /api/triage/assessments` reevaluates the saved records and persists only a completed result that passes `validate_engine_output`. Pending/draft results are refused with HTTP `409`; invalid completed outputs are refused with HTTP `422`. Since the approved classification gate is currently closed, draft output must not be persisted as a final triage assessment.

`GET /api/triage/assessments/{assessment_id}` retrieves a saved final record. A missing record returns HTTP `404` with `assessment_status: "NOT_SAVED"`. The same `assessment_id` is used to find session-scoped observations and saved triage assessment data.

## Access and errors

Current evaluation and assessment endpoints require a valid Supabase bearer token and a `nurse` or `doctor` role. The records endpoint validates UUID format and confirms that the visit belongs to the supplied patient. The service queries assessment-scoped observations by both visit and assessment identifiers.

Expected status meanings include `200` for evaluation/retrieval, `201` for a successful final save, `400` for malformed input or relationship errors, `401` for missing/invalid authentication, `403` for unsupported roles, `404` for an absent saved assessment, `409` for a non-completed/pending evaluation, `422` for invalid engine output, and `500` for unexpected server/database failures. Error text must not contain credentials or unnecessary patient details.

## Clinical approval gate

This contract does not approve the protocol, rules, or clinical use. Before final classification can be enabled, a qualified clinical reviewer must approve the governing protocol/version, rule mapping, observation contract, and expected test outcomes; authorized release evidence must then be recorded and verified. Software tests alone do not satisfy clinical validation. Until those steps are complete, keep classification disabled and show pending/review-required status in the UI.
