# IntelliTriage deployment handoff

This repository is the deployment folder. The existing frontend deploys to GitHub Pages through `.github/workflows/nextjs.yml`; Flask runs separately from `src/backend` using its Dockerfile. No GitHub push or Supabase migration was performed as part of this handoff.

## Before deploying

1. In Supabase, check the migration history and apply only missing SQL files from `src/backend/migrations`. Use the same Supabase project as the Flask backend and apply each file once, in dependency order. Back up the project and review existing RLS policies before changing production data. These live migrations have not been run by this project.
   - Confirm the core `patients`, `visits`, `user_roles`, `clinical_observations` and `doctor_assignments` tables exist. Apply the required older migrations that create those tables first.
   - Apply `20261209_add_assessment_scoped_observations.sql` after `clinical_observations` and `visits` exist. It adds the assessment ID column and explicit authenticated table grants while preserving existing row policies.
   - Apply the nurse-routing migrations needed to create `doctor_assignments` before `20261212_create_medical_history.sql`.
   - Apply `20261212_create_disease_prediction_demo_results.sql` before `20261212_create_disease_prediction_feedback.sql` and `20261212_harden_disease_prediction_demo_access.sql`.
   - Apply `20261217_prediction_snapshot_exact_assignment_link.sql` after the prediction results and doctor assignments exist. Apply `20261218_create_assessment_sessions.sql` after patients, visits, user roles and doctor assignments exist.
   - If the nurse dashboard displays `Unable to create assessment session`, check that the last migration ran in the correct project. It grants authenticated users table-level SELECT/INSERT access; its RLS policies still limit rows. Verify `has_table_privilege(...)` is true for both SELECT and INSERT before retrying.
   - If research prediction writes are denied, confirm the prediction table migrations and service-role table grants are applied to this same project. Configure `SUPABASE_SECRET_KEY` with its `sb_secret_...` value on the Flask host (recommended), or the legacy JWT in `SUPABASE_SERVICE_ROLE_KEY`. Keep either elevated key on the backend only, then restart/redeploy Flask.
   - If observations or medical history still fail after migration, verify authenticated table grants and RLS policies, then refresh the Supabase API schema. The medical-history migration limits doctor reads to assigned patients with accepted or completed assignments.
2. Keep `assessment_id` as the existing assessment workflow identifier. The nurse page creates one UUID per visit assessment, registers that UUID as an `assessment_sessions.id`, and sends it through observation saving, research prediction and doctor assignment. Existing `clinical_observations.assessment_id` and saved `triage_assessments.id` remain unchanged.
3. Build and host the backend container from `src/backend`. Set `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SECRET_KEY`, `ADMIN_SETUP_CODE`, and `FRONTEND_ORIGINS` in the host's secret/environment settings. `SUPABASE_KEY` accepts a publishable key or legacy anon key. `SUPABASE_SECRET_KEY` is the recommended server-only secret; `SUPABASE_SERVICE_ROLE_KEY` remains supported for a legacy `service_role` JWT. Never put an elevated key in a `VITE_` variable. Set `FRONTEND_ORIGINS` to the exact frontend origin, for example `https://hemalath16.github.io` (comma separate additional origins). The backend health check is `GET /api/health`.
4. In GitHub repository Settings → Secrets and variables → Actions → Variables, set `VITE_API_BASE_URL` to the deployed Flask origin with no trailing slash. The Pages workflow uses this variable at build time and fails clearly if it is missing. Confirm Pages is configured to use GitHub Actions.
5. Configure GitHub Pages to serve the existing repository path `/IntelliTriage/`. If the repository name changes, update the workflow's Vite `--base` value.

## Clinical workflow limits

- The nurse page does not run or display the draft clinical evaluator. The existing adult IITT/reference-card engine marks its output as draft shadow mode and has classification disabled. A RED/YELLOW/GREEN triage colour appears only when a completed triage assessment is saved by an approved clinical classification path; new assessments remain unassigned until that clinical approval exists.
- Doctor recommendations require active approved disease-to-specialty mappings, eligible doctor profiles, current availability and an active duty schedule. Missing approved data is reported as no recommendation; the app does not invent a mapping.

For local setup, copy `.env.example` to `.env`, replace the placeholders, and run the backend from `src/backend`. The frontend defaults to localhost only in Vite development; a production build has no localhost fallback and reports a missing API URL.

## Checked in this handoff

- Frontend ESLint and production Vite build with the `/IntelliTriage/` base path. The local build has no production API host; GitHub Actions requires `VITE_API_BASE_URL` and rebuilds with that value.
- Backend Python syntax compilation, 92 focused offline unit tests, model smoke test and `GET /api/health` check.
- Route inventory and frontend-to-backend API path review.

Interactive scripts that ask for staff credentials and tests that write to live Supabase were not run. Live integration still requires the operator's Supabase project, a deployed backend URL, and GitHub Pages settings. Those services cannot be verified from the local repository alone.
