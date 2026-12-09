# Initial integration: backend and Adult IITT observation contract

## What this batch connects

- The nurse observation API stores `visit_id`, `assessment_id`, `observation_code`, typed value, status, timezone-aware `recorded_at`, and server-derived `recorded_by`.
- Repeated observation codes are retained as history. No uniqueness rule is introduced for `(visit_id, observation_code)`.
- Saved-visit triage reads only the rows matching both `visit_id` and `assessment_id`.
- The Member 3 history adapter selects the latest unambiguous row per code for that assessment. Conflicting rows at the same latest timestamp are exposed as `UNKNOWN` and returned in `clinical_observation_history` for review.
- Pregnancy fields saved at visit level are passed to Member 3's input validator. `NOT_ASSESSED` is accepted as a distinct state.
- The existing Member 3 `triage_engine_service.py` on `main` is preserved. Candidate results remain shadow/review-only; this patch does not enable final urgency classification.

## Required database migration

Apply `src/backend/migrations/20261209_add_assessment_scoped_observations.sql` in Supabase SQL Editor before using the new endpoints. The migration adds the `assessment_id` column and the visit-level pregnancy fields. It deliberately does not create a foreign key from observations to `triage_assessments`, because observation rows are recorded during an assessment session before a final triage result may be saved. When a validated assessment is eventually saved, its `triage_assessments.id` reuses the assessment session UUID.

Older observation rows remain with `assessment_id IS NULL`. They are not mixed into a newly scoped assessment.

## API contract

### Save observations

`POST /api/nurse/visits/{visit_id}/observations`

```json
{
  "assessment_id": "UUID generated once when an assessment session begins",
  "observations": [
    {
      "observation_code": "stridor",
      "observation_name": "Stridor",
      "value_type": "BOOLEAN",
      "status": "NO",
      "boolean_value": false,
      "numeric_value": null,
      "text_value": null,
      "unit": null,
      "notes": null
    }
  ]
}
```

The API fills `recorded_at` with UTC time when omitted and always derives `recorded_by` from the authenticated user. A supplied timestamp must include a timezone offset. `observation_code` must be the canonical machine code from the Adult IITT observation catalogue (for example `respiratory_distress`); the triage evaluator uses this code, not the human-readable label. Every reassessment in the same visit must use a new assessment UUID; every repeated save belonging to the same assessment must reuse that UUID.

### Retrieve observations

`GET /api/nurse/visits/{visit_id}/observations?assessment_id={assessment_id}`

Omitting `assessment_id` returns visit history across assessment sessions. Triage evaluation always filters by both visit and assessment.

### Update pregnancy status

`PATCH /api/nurse/visits/{visit_id}/pregnancy`

```json
{
  "pregnancy_status": "NOT_ASSESSED",
  "evidence_source": "UNKNOWN"
}
```

Allowed statuses: `PREGNANT`, `NOT_PREGNANT`, `UNKNOWN`, `NOT_ASSESSED`.
Allowed evidence sources: `REPORTED`, `TEST_CONFIRMED`, `CLINICIAN_CONFIRMED`, `UNKNOWN`.

### Evaluate saved assessment records

`POST /api/triage/evaluate-from-records`

```json
{
  "patient_id": "patient UUID",
  "visit_id": "visit UUID",
  "assessment_id": "same assessment-session UUID used when saving observations"
}
```

The same `assessment_id` is required by `POST /api/triage/assessments`.

## Frontend handoff (not changed in this batch)

The frontend must generate one UUID when an assessment session begins (for example `crypto.randomUUID()`), keep it for that assessment, send it with every observation save, and send it to saved-record evaluation and save endpoints. A reassessment in the same visit receives a new UUID. Do not generate a new UUID for each observation POST.

## Verification

From `src/backend`:

```powershell
python -m compileall -q .
python -m pytest test_clinical_observation_contract_integration.py test_adult_iitt_input.py test_adult_iitt_rules.py test_triage_engine.py -q
python -m pytest test_clinical_release_readiness_service.py -q
git diff --check
```

Supabase route behaviour still requires a test environment with the migration applied and authenticated nurse/doctor accounts. The test module in this batch validates the history adapter and pregnancy input contract without requiring Supabase credentials.
