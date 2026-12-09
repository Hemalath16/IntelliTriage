# IntelliTriage — Initial Integration Status

Review basis: published GitHub repository `Hemalath16/IntelliTriage`, checked 9 December 2026.

## Decision

The project can begin controlled, phase-wise initial integration. It is not yet ready for complete integration, clinical release, or deployment.

## Branch status

- `main` is the current default branch.
- `backend` is 8 commits ahead and 5 commits behind `main` (diverged).
- `frontend` is 8 commits behind `main` with no unique commits in the comparison.
- Do not merge `backend` into `main` wholesale, reset either branch, or force-push. The branches contain overlapping frontend and backend changes, plus incompatible triage-service versions.
- Use a dedicated integration branch and resolve selected files/contracts deliberately.

## Initial integration workstreams

### Member 1 — Frontend

Connect the existing UI to the published API contracts:

- Submit symptoms to `POST /api/clinical/symptoms`.
- Submit vital signs to `POST /api/nurse/visits/<visit_id>/vitals`.
- Submit medical history to `POST /api/clinical/medical-history`.
- Load assessment history from `GET /api/triage/patients/<patient_id>/history`.
- Load a saved assessment from `GET /api/triage/assessments/<assessment_id>`.
- Keep visit and assessment identifiers available across the assessment workflow.

The published `main` versions of the symptom, vital-sign, and medical-history pages still contain local preview/state handling rather than complete API persistence. The history and AI results pages also need their data-fetching integration completed.

### Member 2 — Backend

The published `main` branch contains authentication, patient, nurse, clinical-record, triage, and what-if routes. It currently exposes:

- Auth: `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`.
- Patients: `POST /api/patients`.
- Nurse: `GET /api/nurse/patients`, `POST /api/nurse/visits`, `POST /api/nurse/visits/<visit_id>/vitals`, `GET /api/nurse/visits/<visit_id>/vitals`.
- Clinical records: `POST /api/clinical/symptoms`, `GET /api/clinical/visits/<visit_id>/symptoms`, `POST /api/clinical/medical-history`, `GET /api/clinical/patients/<patient_id>/medical-history`, `POST /api/clinical/assessment-completeness`.
- Triage: manual evaluation, evaluation from saved records, assessment save/retrieval, patient assessment history, and doctor feedback submission/history.
- What-if: `POST /api/triage/what-if`.

The `backend` branch adds observation and pregnancy routes, but they are not yet on `main`. Before those routes are integrated, align them with the Member 3 observation-history contract:

- Preserve repeated observations; do not add uniqueness on `(visit_id, observation_code)`.
- Persist and return `assessment_id` as well as `visit_id`.
- Require timezone-aware `recorded_at` values.
- Retain `recorded_by` and observation status/value fields.
- Provide a deterministic assessment-level snapshot for triage evaluation.

The `backend` branch currently does not persist `assessment_id` in its observation route, while Member 3's history service requires it. Its input validator also rejects duplicate observation names, which conflicts with the agreed repeated-observation behaviour. These items need coordinated correction before the saved-record triage flow uses those observations.

### Member 3 — Clinical logic

- Keep the existing Adult WHO IITT candidate evaluation in review/shadow mode.
- Keep `classification_enabled = False`; do not assign final RED/YELLOW/GREEN urgency until the clinical supervisor has approved the governing source and rule set.
- Align the history/snapshot service with the final backend observation contract.
- Keep department/speciality output dependent on approved mappings; do not invent mappings.
- Do not make nurse feedback a prerequisite for initial release readiness.

## Scope decisions

- Existing doctor feedback remains in the current application scope.
- Nurse feedback is a future application feature and must not block initial integration readiness.
- Multilingual voice-based assessment and hospital EHR/HIS interoperability remain future features.

## Documentation issue

`src/backend/docs/TRIAGE_API_INTEGRATION.md` on `main` currently contains a clinical supervisor checklist rather than API integration documentation. The actual supervisor checklist also exists separately as `CLINICAL_SUPERVISOR_REVIEW_CHECKLIST.md`. Restore the API integration document during the backend documentation pass.

## Integration exit checks

- API request/response contracts are agreed across all three members.
- Observation history is saved and read at the correct assessment level.
- Frontend submission and retrieval flows use the real API responses.
- Existing doctor feedback still works.
- Focused backend and frontend tests pass; Supabase-dependent tests are verified with the configured test environment.
- Candidate clinical rules remain non-final until approved.
