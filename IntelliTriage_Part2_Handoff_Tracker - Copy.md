# IntelliTriage – Part 2 Handoff and Work Tracker

## Project baseline

- Repository: https://github.com/Hemalath16/IntelliTriage
- Source branch: `main`
- Repository commit reviewed: `8f7fe1101ddfe77a7904ff2f801937c7bcd7eabd` (14 December 2026)
- Latest integration PR: https://github.com/Hemalath16/IntelliTriage/pull/18 (merged)
- Old integration branch `intellitriage-final-integration-20261214` is one commit behind `main`.
- `backend` and `integration/initial-integration` branches are substantially behind `main`; `frontend` is diverged. Do not merge them blindly.
- Local project root: `D:\IntelliTriage`
- Backend: `D:\IntelliTriage\src\backend`
- Frontend: `D:\IntelliTriage\src\frontend`
- Supabase is the database/backend platform; Flask/Python is the API backend; React/Vite is frontend.

## Important local-versus-GitHub warning

The user installed ZIP-based updates into the local D-drive project. At least one local doctor-routing installer completed successfully and `python -m py_compile routes\doctor_routing.py` passed. These local changes are not automatically in GitHub.

The GitHub `main` reviewed at the baseline commit still showed:
- Both `doctor_routing_bp` and `clinical_mapping_approval_bp` registered in `app.py`, with duplicate `POST /api/doctor/clinical-routes` implementations in the two route modules.
- The original frontend speciality list hard-coded in `Registration.jsx`.
- The existing dashboard / mapping page code, but not necessarily the latest ZIP-installed local changes.

Before editing or pulling, inspect local Git state and compare local files with `origin/main`. Never `git reset --hard`, overwrite files, or re-download replacements before checking local modifications. Never commit `.env`, credentials, service-role keys, patient data, or local backups.

## Architecture / agreed team split

- **Part 1:** Frontend + ML.
- **Part 2 (this tracker):** Backend + Supabase database migration.
- Integrate only after agreeing on request/response contracts and confirming both parts build/test.

## Status legend

- `[x]` Present in reviewed GitHub source / implementation exists.
- `[~]` Implemented in part, but integration, configuration, migration or live verification remains.
- `[ ]` Not implemented or not yet verified.
- A feature is not considered complete merely because its file exists. Completion requires tests and evidence.

# A. What is already implemented (GitHub source review)

## Backend and database foundations

- [x] Flask application and role-based blueprints exist (`src/backend/app.py`).
- [x] Supabase access helpers and staff authentication exist.
- [x] Patient, visit, symptom, vital-sign, medical-history and clinical-observation APIs exist.
- [x] Adult IITT input validation, observation catalogue, rules evaluator, reference-card evaluator, explanation and release-readiness services exist.
- [x] Adult IITT evaluator explicitly runs in draft/shadow mode: `awaiting_clinical_approval`; no final category/urgency is assigned.
- [x] Doctor weekly schedules and availability schema/API exist (`doctor_schedules`, `doctor_availability`, `doctor_availability_events`).
- [x] Central speciality route table exists: `clinical_specialty_routes`.
- [x] Speciality routing priority table migration exists: `20261214_clinical_specialty_route_priority.sql`.
- [x] Doctor assignment table and nurse/doctor routing endpoints exist.
- [x] Assignment lifecycle supports `REQUESTED`, `ACCEPTED`, `DECLINED`, `CANCELLED`, `COMPLETED`.
- [x] Doctor clinical-record retrieval endpoint exists and scopes the assignment to the logged-in doctor.
- [x] Disease-prediction feedback table/API exists; doctor feedback is tied to an accepted/completed assignment and matching prediction/patient/visit.
- [x] Offline doctor-feedback export/training script exists and strips patient/visit/doctor identifiers from output rows.
- [x] 14 SQL files exist under `src/backend/migrations` (including a verification SQL file).
- [x] 61 backend test files exist in the repository tree.

## Frontend and ML already present

- [x] React/Vite application with receptionist, nurse, doctor and admin screens exists.
- [x] Nurse dashboard and Symptom Assessment pages exist.
- [x] Structured clinical observation UI exists.
- [x] Nurse ML prediction/routing panel exists.
- [x] Doctor dashboard, patient list, availability and clinical review pages exist.
- [x] Doctor disease-prediction feedback component exists.
- [x] Research-only sparse symptom model artifact exists.
- [x] Sparse research model uses TF-IDF + Logistic Regression and returns top-3 candidates.
- [x] SymbiPredict data file is committed: 4,961 rows, 41 disease labels, with sparse model schema listing 126 symptom features.

# B. Known gaps / blockers confirmed from source

- [ ] **Clinical mappings are not seeded/approved in the repository.** Prior live database checks reported zero approved route mappings and zero route priorities. Re-run SQL audit before relying on that count.
- [ ] **Governance authorization is not fully centralized in GitHub `main`.** Do not assume `CLINICAL_GOVERNANCE_REVIEWER_USER_IDS` works just because it was discussed. Verify the local installer and backend implementation. Preferred long-term design: a Supabase reviewer-permission table with backend enforcement and audit history, not doctor UUIDs hard-coded in `app.py`.
- [ ] **Duplicate clinical mapping API:** `doctor_routing.py` and `clinical_mapping_approval.py` both implement `POST /api/doctor/clinical-routes`, and both blueprints were registered in the reviewed `main` `app.py`. Keep one authoritative implementation.
- [ ] **Speciality list is hard-coded:** `Registration.jsx` has nine speciality values. Dynamic speciality master table/API/dropdown is still needed.
- [ ] **41 model labels are not 41 approved speciality mappings.** The mapping must be reviewed label by label by an appropriately qualified clinician. Never invent/auto-approve routes or priorities.
- [ ] **Priorities need evidence:** rank 1–20 and source/reason are stored in `clinical_specialty_route_priorities`; priority is routing order, not patient urgency.
- [ ] **Draft evaluator persistence gap:** evaluator results are draft/shadow and final triage save rejects anything except `evaluation_status == completed`. Doctor clinical record reads `triage_assessments`, so a separate draft-evaluation persistence/retrieval path is required if doctors must see draft findings.
- [ ] **Two feedback streams must remain separate:** triage urgency feedback and disease-prediction feedback are not the same table/process.
- [ ] **Frontend ML feedback UI gap:** backend accepts `CORRECT`, `PARTIALLY_CORRECT`, `INCORRECT`; current feedback UI exposes Agree/Disagree only. Part 1 should reconcile.
- [ ] **Approved Random Forest disease model is not operational:** `intellitriage_disease_model.joblib` and its validation report are zero bytes in reviewed GitHub; `approved_disease_training.csv` contains only headers; `DISEASE_PREDICTION_ENABLED` defaults false and requires exact hash + approved model registry record. Keep disabled.
- [ ] **GitHub Pages workflow failed before dependency installation/build** because Pages site was not configured (`Get Pages site failed / Not Found`). This is a deployment configuration failure, not evidence that `npm run build` failed.
- [ ] **Fresh backend setup:** pandas, scikit-learn, joblib are in `requirements-additions.txt`, not the main pinned `requirements.txt`; setup documentation/installation must account for them.

# C. Part 2 – Backend + Database: execution plan

## Phase 0 – Protect and align the local project (do first)

- [ ] 0.1 Stop Flask/Vite before file replacements.
- [ ] 0.2 Inspect local branch, status, commit and uncommitted changes.
- [ ] 0.3 Compare local D-drive changes with `origin/main`.
- [ ] 0.4 Create a local backup of changed files and ensure `.env` is excluded.
- [ ] 0.5 Create a new working branch from the correct `main` baseline only after local changes are reviewed/preserved.

PowerShell commands (from any directory):

```powershell
cd D:\IntelliTriage
git status --short --branch
git branch --show-current
git log -1 --oneline
git fetch origin
git status -sb
git diff --stat
git diff --cached --stat
```

Do not run `git pull`, `git reset --hard`, or `git checkout -- .` until the output is reviewed.

## Phase 1 – Supabase schema and data audit (read-only first)

- [ ] 1.1 Run SQL `PART2_DB_01_TABLE_INVENTORY`.
- [ ] 1.2 Run SQL `PART2_DB_02_RLS_STATUS`.
- [ ] 1.3 Run SQL `PART2_DB_03_CLINICAL_ROUTE_STATUS`.
- [ ] 1.4 Run SQL `PART2_DB_04_APPROVED_DOCTOR_SPECIALITIES`.
- [ ] 1.5 Run SQL `PART2_DB_05_ASSIGNMENT_STATUS`.
- [ ] 1.6 Record results before running any migration.

### SQL: PART2_DB_01_TABLE_INVENTORY

```sql
WITH required(table_name) AS (
  VALUES
    ('staff_profiles'), ('user_roles'), ('patients'), ('visits'),
    ('patient_symptoms'), ('vital_signs'), ('medical_history'),
    ('clinical_observations'), ('triage_assessments'),
    ('doctor_schedules'), ('doctor_availability'),
    ('doctor_availability_events'), ('clinical_specialty_routes'),
    ('clinical_specialty_route_priorities'), ('doctor_assignments'),
    ('disease_prediction_model_registry'), ('disease_prediction_results'),
    ('disease_prediction_demo_results'), ('disease_prediction_feedback')
)
SELECT table_name,
       to_regclass('public.' || table_name) IS NOT NULL AS exists
FROM required
ORDER BY table_name;
```

### SQL: PART2_DB_02_RLS_STATUS

```sql
SELECT c.relname AS table_name,
       c.relrowsecurity AS rls_enabled,
       c.relforcerowsecurity AS rls_forced
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind IN ('r', 'p')
  AND c.relname IN (
    'staff_profiles', 'user_roles', 'patients', 'visits',
    'patient_symptoms', 'vital_signs', 'medical_history',
    'clinical_observations', 'triage_assessments',
    'doctor_schedules', 'doctor_availability',
    'doctor_availability_events', 'clinical_specialty_routes',
    'clinical_specialty_route_priorities', 'doctor_assignments',
    'disease_prediction_model_registry', 'disease_prediction_results',
    'disease_prediction_demo_results', 'disease_prediction_feedback'
  )
ORDER BY c.relname;
```

### SQL: PART2_DB_03_CLINICAL_ROUTE_STATUS

```sql
SELECT approval_status, is_active, COUNT(*) AS records
FROM public.clinical_specialty_routes
GROUP BY approval_status, is_active
ORDER BY approval_status, is_active;

SELECT r.presentation_key, r.department, r.speciality,
       r.approval_status, r.is_active,
       p.priority_rank, p.is_active AS priority_is_active
FROM public.clinical_specialty_routes r
LEFT JOIN public.clinical_specialty_route_priorities p
  ON p.presentation_key = r.presentation_key
ORDER BY r.presentation_key;
```

If the priority table does not exist, record that and do not run the second SELECT until its migration has been reviewed/applied.

### SQL: PART2_DB_04_APPROVED_DOCTOR_SPECIALITIES

```sql
SELECT specialization, COUNT(*) AS approved_doctors
FROM public.staff_profiles
WHERE LOWER(role) = 'doctor'
  AND LOWER(approval_status) = 'approved'
  AND NULLIF(BTRIM(specialization), '') IS NOT NULL
GROUP BY specialization
ORDER BY specialization;
```

### SQL: PART2_DB_05_ASSIGNMENT_STATUS

```sql
SELECT assignment_status, COUNT(*) AS records
FROM public.doctor_assignments
GROUP BY assignment_status
ORDER BY assignment_status;
```

## Phase 2 – Migration reconciliation (never blindly rerun)

- [ ] 2.1 Compare actual Supabase tables/columns/constraints with repository migration files.
- [ ] 2.2 Identify migrations already applied (use the team's actual migration history if available; otherwise compare schema carefully).
- [ ] 2.3 Check duplicates before unique-index migrations.
- [ ] 2.4 Apply only missing, reviewed migrations in dependency order.
- [ ] 2.5 Run `20261211_verify_nurse_routing_schema.sql` after relevant schema work.

Existing migration files in `src/backend/migrations`:

- `20261209_add_assessment_scoped_observations.sql`
- `20261210_admin_dashboard_audit.sql`
- `20261211_nurse_routing_availability.sql`
- `20261211_doctor_assignment_active_guard.sql` (later migration `20261213_allow_multiple_doctor_assignments.sql` removes its one-active-assignment-per-doctor index; follow the actual dependency/history)
- `20261211_doctor_schedule_weekday_convention.sql`
- `20261211_nurse_routing_constraint_patch.sql`
- `20261211_verify_nurse_routing_schema.sql` (verification SQL, not a schema migration)
- `20261212_disease_prediction.sql`
- `20261212_create_disease_prediction_feedback.sql`
- `20261212_harden_disease_prediction_demo_access.sql`
- `20261213_allow_multiple_doctor_assignments.sql`
- `20261213_require_diagnosis_for_new_prediction_feedback.sql`
- `20261214_clinical_specialty_route_priority.sql`
- `20261214_doctor_assignment_integrity.sql`

## Phase 3 – Central clinical governance authorization

- [ ] 3.1 Remove duplicate mapping-approval route implementation; keep one endpoint and one authority.
- [ ] 3.2 Implement a database-backed clinical reviewer permissions table (multiple active reviewers; audit who granted/revoked access). Do not store IDs in `app.py` or hard-code individual doctors.
- [ ] 3.3 Backend verifies authenticated user, approved staff profile, doctor role, active reviewer permission and speciality scope on every approval/priority API call.
- [ ] 3.4 Record reviewer identity, source reference, protocol/version, timestamp and decision.
- [ ] 3.5 Keep ordinary doctors' daily dashboard free of governance tasks; expose governance page only to authorized reviewers.
- [ ] 3.6 Test unauthorized doctor, nurse and admin requests return 403 where appropriate; authorized reviewer succeeds.

## Phase 4 – Dynamic speciality master data

- [ ] 4.1 Add a `medical_specialties` (or agreed equivalent) master table with unique canonical name/slug, active flag and audit fields.
- [ ] 4.2 Seed only the existing nine configured specialities from `Registration.jsx` after verifying exact spelling/duplicates.
- [ ] 4.3 Add admin-only list/create/update/activate/deactivate APIs.
- [ ] 4.4 Change staff registration validation to accept only active master-table specialities.
- [ ] 4.5 Change registration dropdown to fetch active specialities from API.
- [ ] 4.6 Keep historical staff records intact if a speciality is deactivated; exclude inactive speciality from new registrations/routing.
- [ ] 4.7 Test a new doctor joining an existing speciality (no code/UUID changes) and a new speciality (admin adds it, governance reviews mappings, new doctor becomes eligible after approval + schedule).

## Phase 5 – Disease-to-speciality mapping registry and routing priorities

- [ ] 5.1 Extract the exact 41 class labels from the committed SymbiPredict dataset/model artifact (do not type labels from memory).
- [ ] 5.2 Create a review queue for model labels that do not yet have approved routes; pending queue records must not be treated as approved mappings.
- [ ] 5.3 Qualified reviewers propose department/speciality with real clinical source and protocol/version evidence.
- [ ] 5.4 Approval API writes only reviewed entries into `clinical_specialty_routes` with `APPROVED`, `is_active=true`, reviewer ID and timestamps.
- [ ] 5.5 Reviewer records `clinical_specialty_route_priorities` only when clinically justified; rank is 1–20 and is not urgency or ML confidence.
- [ ] 5.6 Add change/revocation audit and prevent silent overwrites of approved/rejected routes.
- [ ] 5.7 Verify batch recommendations handle partial/unmapped candidates transparently and never silently invent mappings or primary speciality.
- [ ] 5.8 Do not bulk-approve all 41 disease labels. Some may be ambiguous or require more than one clinical pathway.

## Phase 6 – Doctor eligibility and assignment lifecycle

- [ ] 6.1 Verify approved doctors are discovered dynamically from `staff_profiles` and matching `user_roles`.
- [ ] 6.2 Verify exact speciality equality/canonicalization between profiles and route records.
- [ ] 6.3 Verify `doctor_availability` status plus `doctor_schedules` day/time/timezone are both required for availability.
- [ ] 6.4 Verify current date/time and weekday convention: Monday=0 through Sunday=6; times use Asia/Kolkata where configured.
- [ ] 6.5 Verify nurse batch recommendation response contains eligible and unavailable doctors with clear reasons.
- [ ] 6.6 Verify nurse assignment request validates patient/visit ownership, approved route, doctor speciality, active schedule and availability.
- [ ] 6.7 Verify duplicate active assignment constraint allows one doctor to hold different patients/visits but prevents duplicate active doctor+patient+visit rows.
- [ ] 6.8 Verify doctor can accept/decline only their own `REQUESTED` assignment; record response note/time.
- [ ] 6.9 Verify accepted doctor can retrieve only their assigned patient record.
- [ ] 6.10 Run complete synthetic assignment test and verify DB rows/status transitions.

## Phase 7 – Persist draft clinical evaluator findings for doctor review

- [ ] 7.1 Design a separate `clinical_evaluation_drafts` table linked to patient, visit and assessment session.
- [ ] 7.2 Store evaluator payload as draft/shadow JSON, ruleset version, source/protocol version, evaluator timestamp and creator.
- [ ] 7.3 Never write draft findings into `triage_assessments` as if they were completed final triage results.
- [ ] 7.4 Add authenticated nurse save/re-evaluate endpoint and doctor assigned-record retrieval.
- [ ] 7.5 Add separate doctor feedback table for draft clinical evaluator findings; keep it separate from `doctor_feedback_history` (triage urgency feedback) and `disease_prediction_feedback` (ML feedback).
- [ ] 7.6 Doctor can agree/disagree with draft findings and add rationale; disagreement requires notes.
- [ ] 7.7 Display draft status and reviewer feedback on Nurse/Doctor screens; no final RED/YELLOW/GREEN urgency or disposition is generated while clinical approval is pending.

## Phase 8 – Prediction feedback backend and offline learning controls

- [ ] 8.1 Verify `disease_prediction_feedback` foreign keys, RLS, grants and service-role access.
- [ ] 8.2 Verify only the assigned doctor can feedback on a prediction linked to their accepted/completed assignment.
- [ ] 8.3 Verify statuses `CORRECT`, `PARTIALLY_CORRECT`, `INCORRECT`, required confirmed diagnosis and required comments for partial/incorrect.
- [ ] 8.4 Keep prediction feedback and draft triage feedback as separate records.
- [ ] 8.5 Ensure feedback export is de-identified and restricted to expected model version and supported diagnosis labels.
- [ ] 8.6 Run export-only first; inspect exported row count and skipped reasons before training.
- [ ] 8.7 Candidate model must be validated and reviewed; never automatically replace the live artifact.

## Phase 9 – Security, tests and release

- [ ] 9.1 Add/complete backend unit tests for speciality CRUD, reviewer permissions, route approvals, priorities, doctor eligibility, assignments and draft evaluator storage.
- [ ] 9.2 Add Supabase integration tests using a dedicated test project/records; do not use real patient data.
- [ ] 9.3 Verify RLS, least-privilege grants and object-level authorization.
- [ ] 9.4 Install backend dependencies cleanly from documented requirements (including pandas, scikit-learn, joblib).
- [ ] 9.5 Run backend compile and tests.
- [ ] 9.6 Run frontend build/lint as the shared integration gate.
- [ ] 9.7 Fix GitHub Actions Pages configuration or remove Pages deployment workflow if Pages is not the chosen deployment target. The last run failed at `actions/configure-pages` because Pages was not enabled; npm build had not started.
- [ ] 9.8 Review environment variables and deployment secrets; never commit `.env`.
- [ ] 9.9 Clean obsolete backup/archive files only after final tagged backup and verified release.
- [ ] 9.10 Produce final end-to-end test report and handover documentation.

# D. End-to-end acceptance test

Use synthetic demo patients only. Do not use fabricated doctor approvals or fake clinical outcomes.

- [ ] Patient registered and approved workflow complete.
- [ ] Visit created and linked to correct patient.
- [ ] Symptoms, history, vitals and observations saved.
- [ ] Draft IITT evaluator result saved as draft and visible to doctor.
- [ ] Research ML top-three prediction saved with model version and score disclaimer.
- [ ] Approved speciality mapping/priority loaded from Supabase.
- [ ] Eligible doctor discovered using profile + speciality + availability + active duty schedule.
- [ ] Nurse sends assignment request.
- [ ] Doctor receives and accepts or declines assignment.
- [ ] Accepted doctor opens correct patient/visit details.
- [ ] Doctor reviews ML candidates and draft evaluator findings.
- [ ] Doctor submits ML feedback with confirmed diagnosis/comments.
- [ ] Doctor submits separate evaluator feedback if applicable.
- [ ] Feedback is saved with model/ruleset version and assignment linkage.
- [ ] Offline export is de-identified and creates a candidate dataset only.
- [ ] Candidate model validation report is reviewed; live model remains unchanged.

# E. Working rules for future chat sessions

1. Work on **Part 2 only** unless an agreed API contract requires a Part 1 change.
2. Use `main` commit `8f7fe1101ddfe77a7904ff2f801937c7bcd7eabd` as the repository baseline, but first inspect local D-drive modifications because ZIP-installed changes may be newer.
3. Before modifying code, inspect the exact current local file(s) and related API/schema. Never invent function names, endpoints, fields or SQL columns.
4. When code changes are required, provide complete replacement files (not snippets) and a ZIP that preserves the exact paths relative to `D:\IntelliTriage`.
5. User downloads ZIP to `D:\IntelliTriage\<ZIP_NAME>.zip`; provide PowerShell commands that use that exact location and destination paths.
6. Every installer must: verify expected source version/markers, back up each target, replace only intended files, verify result markers, and stop safely on mismatch. Never overwrite an unverified file.
7. For every SQL block, provide a unique query name, say whether it is read-only or changes schema/data, list prerequisites, and state where to run it (Supabase SQL Editor). Do not ask user to rerun a migration without checking whether it was already applied.
8. After each task, update the tracker: status, changed files/migration, commands run, test output, remaining blocker, and next task.
9. Do not claim code is tested unless the actual local command/test result is available.
10. Never invent clinical mapping, WHO rule interpretation, clinical approval, model approval or doctor confirmation.

# F. Next action (start here)

Do not change code or run migrations yet. First run these PowerShell commands and paste the complete output:

```powershell
cd D:\IntelliTriage
git status --short --branch
git branch --show-current
git log -1 --oneline
git fetch origin
git status -sb
git diff --stat
git diff --cached --stat
```

Then run the five read-only SQL audits in Phase 1, one by one, and save their results. After that, reconcile actual Supabase schema against the migration files before making the first Part 2 change.

# G. New-chat continuation prompt

I am continuing the IntelliTriage project. Work on Part 2: Backend + Supabase Database Migration only. Use this handoff tracker as the current status. Repository: https://github.com/Hemalath16/IntelliTriage. Baseline reviewed main commit: `8f7fe1101ddfe77a7904ff2f801937c7bcd7eabd`. Local project root: `D:\IntelliTriage`. Do not assume local ZIP-installed changes are in GitHub. First inspect local Git status and compare with origin/main. Follow the phases in this tracker in order, use named SQL queries, avoid rerunning migrations blindly, provide full replacement files in a ZIP with exact paths when code changes are necessary, give D-drive PowerShell installation commands, and update task statuses after every completed task. Never invent clinical mappings or approvals.
