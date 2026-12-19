# API and workflow integration report

## Connected user flows

- Login and staff role navigation use the central `src/frontend/src/services/api.js` request wrapper and existing `/api/auth/*` routes.
- Nurse patient registration, patient search, visits, symptoms, vitals and medical history connect to patient, nurse and clinical record blueprints.
- `20261212_create_medical_history.sql` supplies the missing medical-history table and role-aware access policies; doctor reads are limited to accepted or completed assignments.
- Nurse structured observations use the assessment UUID through `/api/nurse/visits/<visit_id>/observations`. The nurse screen no longer runs or displays draft clinical evaluator output.
- Assessment session registration now uses `/api/triage/assessment-sessions`; research prediction and doctor assignment carry that same ID into their records.
- Approved disease-to-speciality routing, doctor availability, assignment acceptance, doctor clinical review and doctor feedback use the existing routing, availability, review and prediction-feedback blueprints.
- The backend Supabase client now sends new `sb_publishable_...` and `sb_secret_...` keys as API keys instead of invalid bearer JWTs, while preserving signed-in user JWTs. Legacy JWT keys retain their prior behavior.
- Research predictions remain separately labeled and stored as `RESEARCH_ONLY`; they do not become a confirmed diagnosis.

## Deployment prerequisites and limits

- The assessment-session migration is in source but must be applied to Supabase before the new session workflow can run. The backend returns a useful API error if session validation fails.
- The clinical-observation scope/grant migration and disease-prediction results migration must also be applied if missing. The frontend now displays safe, actionable database errors returned by the observation/history endpoints.
- Existing tables use `assessment_id` for clinical observations and saved triage assessments. The session UUID is deliberately reused as the assessment ID; no rename or duplicate clinical table is introduced.
- Supabase credentials, schema state, live auth/role records, the remote API, and Pages settings are not available locally; live integration and RLS behavior remain to be confirmed in the target project.
- The sparse symptom model is research-only and loads its committed joblib artifact. Doctor recommendation and assignment remain gated by active approved mapping and current doctor eligibility/availability.
- Mocked endpoint integration checks cover prediction persistence and approved doctor recommendation grouping. The live Supabase insert and live doctor registry lookup still need confirmation from the deployed backend because this environment cannot reach the remote Supabase API.
- Clinical triage remains unassigned unless an approved clinical classification path produces a completed, saved assessment. The draft evaluator is not shown or used to assign a colour.
