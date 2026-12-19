# IntelliTriage repository baseline — 2026-12-19

## Scope and method

This baseline was recorded before changes for the master execution prompt. The active application is under `src/`; root-level bundles, backups, and historical packages were treated as references rather than active code. Credentials and patient data were not inspected.

## Git state

- Local branch: `main` at `715beb3132e5a478cd50859302c68ede28d44f0e`.
- Working tree: clean before this report was created.
- Cached `origin/main`: same commit; local comparison was `0` ahead and `0` behind.
- GitHub connector confirmed the latest default-branch commit is the same SHA.
- A direct `git fetch origin` could not update `.git/FETCH_HEAD` because of local permission denial. Remote verification therefore used the connected GitHub repository view; the cached remote tracking ref was not refreshed.

## Project inventory

| Module | Current implementation | Working status from repository evidence | Missing work / dependencies |
|---|---|---|---|
| Frontend and routing | Vite/React under `src/frontend/src`; `App.jsx` routes registration, visit, symptom, vitals, nurse, doctor, admin, and history pages | Existing app and role-specific dashboards are present; this baseline did not execute the app | Runtime/build verification and page-by-page contract review remain outstanding |
| Authentication and roles | Flask auth/staff routes and services; protected React dashboard flow | Existing backend tests cover auth and staff operations | Runtime authorization matrix needs execution against configured development auth/database |
| Patient and visit workflow | Patient registration, nurse patient list, visit creation, vitals, symptoms and medical history routes/pages | APIs and pages exist in the active tree | Full workflow integration needs a configured test environment and end-to-end verification |
| Assessment sessions and observations | `20261218_create_assessment_sessions.sql`; assessment-scoped observation migration and services | Session/observation components and resume tests exist | Verify deployed database schema and constraints; local files do not prove migration application |
| Adult IITT inputs and candidate rules | Adult observation catalogue, input/validation, reference-card and candidate-rules services | Draft evaluation exists; services explicitly keep `classification_enabled` false | Qualified clinical review, source/version confirmation, and approval evidence are pending |
| Triage engine and APIs | `routes/triage.py`, `services/triage_engine_service.py`, completeness, evaluation, persistence, history and feedback paths | Existing audit documents draft-only evaluation and blocks saving a final result without completed approved output | Verify API behavior in runtime; do not enable urgency classification before approval |
| Clinical protocol documentation | WHO Adult IITT mapping, traceability, observation checklist, input requirements, test matrix, supervisor checklist | Documents identify pending review and no authorization to automate classification | Reviewer identity, protocol version, approved rule IDs, signed approval, and validation evidence are missing |
| Disease prediction | Separate research/demo prediction services, model metadata and migrations | Audit documents it as separate from triage; existing integrations preserve prediction records independently | Model approval status and live database configuration require runtime verification |
| Doctor routing and feedback | Clinical mapping approval, recommendations, assignments, availability, doctor dashboard and feedback services | Existing audit documents guards against unapproved routes and premature record access | Actual approved clinical mappings and staffed/available doctors depend on operational setup |
| Database and RLS | SQL migrations under `src/backend/migrations` for sessions, observations, prediction, routing and feedback | Migration sources exist locally | No database connection or migration execution was performed; deployed schema/RLS state is unverified |
| Tests and CI | Numerous Flask test modules, frontend package scripts, GitHub Actions | Test inventory exists in source | Not yet executed for this baseline; some tests require configured credentials/data |
| Deployment | `DEPLOYMENT.md`, frontend workflow and environment-based API setup | Deployment documentation/configuration exists | Live deployment was not inspected or verified; required hosting variables and origins must be verified in target environments |

## Clinical release gate

The project documents WHO Adult IITT as the candidate protocol source, but the approved edition/version and clinical authorization are still pending. `CLINICAL_SUPERVISOR_REVIEW_CHECKLIST.md`, `WHO_IITT_ADULT_RULE_TRACEABILITY.md`, and `WHO_IITT_ADULT_TEST_CASE_MATRIX.md` leave approval fields pending. Candidate rule services and engine metadata keep classification disabled. The triage API audit states final urgency remains empty and final assessment persistence is gated. Thus no final urgency classification is authorized by the repository evidence available at baseline.

## Baseline findings

1. The main application already has substantial patient, visit, symptom, vital-sign, assessment-session, observation, triage-review, disease-prediction, routing, feedback, and dashboard code. Creating parallel pages, APIs, tables, or models would duplicate existing components.
2. The disease prediction path is designed as a separate output and must remain separate from triage urgency.
3. The safe current triage outcome is a draft/review-required or pending status, without an urgency category. Missing information must remain unknown and cannot be translated into a negative finding.
4. Migration files establish proposed schema, not the actual state of a Supabase project. No production changes or deployment actions were taken.
5. The existing root `README.txt` is a frontend configuration handoff rather than a comprehensive product README. `src/backend/README.md` describes backend endpoints and already notes that approved clinical rules are pending.

## Work completed after baseline

- Reconciled `TRIAGE_ENGINE_CONTRACT.md` with the live draft/pending response, identifier meanings, and final-save gate. No clinical logic was changed.
- Corrected the nurse panel copy to state that draft rules are only for clinician review and do not assign an urgency category.
- Fixed the nurse assessment history integration: the frontend called `/api/nurse/assessment-history`, which was absent from the active Flask routes. Added a nurse-only endpoint that returns saved triage records and their patient display fields through the authenticated Supabase client; connected the AI triage results page to that saved backend data.
- Added route tests for successful retrieval and role denial.
- Follow-up read-only check of the configured Supabase routing data found zero active approved `clinical_specialty_routes` and approved doctor profiles in Cardiology, General Medicine, Gynecology, Neurology, and Pulmonology. Therefore no condition can currently resolve to a doctor. The nurse UI now distinguishes this configuration state from request failures, lists conditions awaiting review, and offers route refresh/retry plus clear doctor-review steps.
- Kept clinical classification disabled. Protocol approval and clinical validation remain pending and require qualified reviewer evidence.

## Verification after changes

- Python: 129 selected triage, Adult IITT input/rules/observation, release-readiness, integration, and new history-route tests passed.
- Frontend: `npm.cmd run lint` passed; `npm.cmd run build` passed. Vite reported its existing bundle-size advisory for the ~571 kB minified JS chunk.
- No live Supabase migration, remote database, or deployment was executed or verified.
- The Supabase check was read-only and did not expose credentials or patient records.

## Evidence references

- `docs/TRIAGE_MAPPING_AUDIT.md`
- `src/backend/README.md`
- `src/backend/docs/TRIAGE_API_INTEGRATION.md`
- `src/backend/docs/TRIAGE_ENGINE_CONTRACT.md`
- `src/backend/docs/CLINICAL_SUPERVISOR_REVIEW_CHECKLIST.md`
- `src/backend/docs/WHO_IITT_ADULT_RULE_TRACEABILITY.md`
- `src/backend/docs/WHO_IITT_ADULT_TEST_CASE_MATRIX.md`
- `src/backend/services/clinical_release_readiness_service.py`
- `src/backend/routes/triage.py`
- `src/backend/services/triage_engine_service.py`
