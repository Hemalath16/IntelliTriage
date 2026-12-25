-- Read-only Supabase SQL Editor checklist for Clinical Triage dependencies.
-- Run after applying the ordered migrations listed in the repository.
-- This script creates, updates, or deletes no data or schema objects.

WITH required_tables(object_name, relation_name) AS (
    VALUES
      ('auth.users', 'auth.users'),
      ('user_roles', 'public.user_roles'),
      ('patients', 'public.patients'),
      ('visits', 'public.visits'),
      ('clinical_observations', 'public.clinical_observations'),
      ('assessment_sessions', 'public.assessment_sessions'),
      ('patient_symptoms', 'public.patient_symptoms'),
      ('vital_signs', 'public.vital_signs'),
      ('disease_prediction_demo_results', 'public.disease_prediction_demo_results'),
      ('doctor_assignments', 'public.doctor_assignments'),
      ('clinical_triage_rulesets', 'public.clinical_triage_rulesets'),
      ('clinical_triage_ruleset_audit', 'public.clinical_triage_ruleset_audit'),
      ('clinical_triage_result_traces', 'public.clinical_triage_result_traces')
)
SELECT object_name, to_regclass(relation_name) IS NOT NULL AS exists
FROM required_tables
ORDER BY object_name;

SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND (table_name, column_name) IN (
      ('patient_symptoms', 'assessment_session_id'),
      ('patient_symptoms', 'visit_id'),
      ('vital_signs', 'assessment_session_id'),
      ('vital_signs', 'visit_id'),
      ('clinical_observations', 'assessment_id'),
      ('clinical_observations', 'visit_id'),
      ('clinical_triage_result_traces', 'patient_id'),
      ('clinical_triage_result_traces', 'visit_id'),
      ('clinical_triage_result_traces', 'assessment_session_id'),
      ('clinical_triage_result_traces', 'ruleset_id'),
      ('clinical_triage_result_traces', 'approval_reference'),
      ('clinical_triage_result_traces', 'classification_status'),
      ('clinical_triage_result_traces', 'evaluator_result')
  )
ORDER BY table_name, column_name;

SELECT n.nspname AS schema_name, c.relname AS table_name,
       c.relrowsecurity AS rls_enabled, c.relforcerowsecurity AS rls_forced
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname IN (
      'clinical_observations', 'assessment_sessions', 'patient_symptoms', 'vital_signs',
      'clinical_triage_rulesets', 'clinical_triage_ruleset_audit',
      'clinical_triage_result_traces'
  )
ORDER BY c.relname;

SELECT schemaname, tablename, policyname, roles, cmd
FROM pg_policies
WHERE schemaname = 'public'
  AND tablename IN (
      'clinical_observations', 'assessment_sessions', 'patient_symptoms', 'vital_signs',
      'clinical_triage_rulesets', 'clinical_triage_ruleset_audit',
      'clinical_triage_result_traces'
  )
ORDER BY tablename, policyname;

WITH required_policies(table_name, policy_name) AS (
    VALUES
      ('assessment_sessions', 'assessment_sessions_staff_read'),
      ('assessment_sessions', 'assessment_sessions_staff_insert'),
      ('clinical_triage_rulesets', 'clinical_triage_rulesets_staff_read'),
      ('clinical_triage_result_traces', 'clinical_triage_result_traces_staff_read')
)
SELECT r.table_name, r.policy_name,
       EXISTS (
         SELECT 1 FROM pg_policies p
         WHERE p.schemaname = 'public'
           AND p.tablename = r.table_name
           AND p.policyname = r.policy_name
       ) AS present
FROM required_policies r
ORDER BY r.table_name, r.policy_name;

SELECT indexname, tablename, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN (
      'clinical_observations', 'assessment_sessions', 'patient_symptoms', 'vital_signs',
      'clinical_triage_rulesets', 'clinical_triage_ruleset_audit',
      'clinical_triage_result_traces'
  )
ORDER BY tablename, indexname;

WITH required_indexes(table_name, index_name) AS (
    VALUES
      ('clinical_observations', 'idx_clinical_observations_visit_assessment_code_time'),
      ('assessment_sessions', 'idx_assessment_sessions_visit'),
      ('assessment_sessions', 'uq_assessment_sessions_id_visit'),
      ('patient_symptoms', 'idx_patient_symptoms_assessment_session'),
      ('vital_signs', 'idx_vital_signs_assessment_session'),
      ('clinical_triage_rulesets', 'clinical_triage_rulesets_one_active_per_protocol'),
      ('clinical_triage_rulesets', 'clinical_triage_rulesets_status_idx'),
      ('clinical_triage_result_traces', 'clinical_triage_result_traces_session_idx')
)
SELECT r.table_name, r.index_name,
       EXISTS (
         SELECT 1 FROM pg_indexes i
         WHERE i.schemaname = 'public'
           AND i.tablename = r.table_name
           AND i.indexname = r.index_name
       ) AS present
FROM required_indexes r
ORDER BY r.table_name, r.index_name;

SELECT conrelid::regclass AS table_name, conname, contype,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace
  AND conrelid IN (
      to_regclass('public.clinical_observations'),
      to_regclass('public.assessment_sessions'),
      to_regclass('public.patient_symptoms'),
      to_regclass('public.vital_signs'),
      to_regclass('public.clinical_triage_rulesets'),
      to_regclass('public.clinical_triage_ruleset_audit'),
      to_regclass('public.clinical_triage_result_traces')
  )
ORDER BY table_name, conname;

SELECT p.oid::regprocedure AS function_name,
       has_function_privilege('service_role', p.oid, 'EXECUTE') AS service_role_can_execute,
       has_function_privilege('authenticated', p.oid, 'EXECUTE') AS authenticated_can_execute
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public'
  AND p.proname IN (
      'approve_clinical_triage_ruleset',
      'activate_clinical_triage_ruleset',
      'reject_clinical_triage_trace_mutation'
  )
ORDER BY p.oid::regprocedure::text;

SELECT t.tgname AS trigger_name, t.tgrelid::regclass AS table_name,
       pg_get_triggerdef(t.oid) AS definition
FROM pg_trigger t
WHERE NOT t.tgisinternal
  AND t.tgrelid = to_regclass('public.clinical_triage_result_traces')
ORDER BY t.tgname;

SELECT EXISTS (
  SELECT 1 FROM pg_trigger t
  WHERE NOT t.tgisinternal
    AND t.tgrelid = to_regclass('public.clinical_triage_result_traces')
    AND t.tgname = 'clinical_triage_result_traces_append_only'
) AS append_only_trace_trigger_present;

SELECT
  CASE WHEN to_regclass('public.clinical_observations') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_observations', 'INSERT') END AS authenticated_can_insert_observations,
  CASE WHEN to_regclass('public.clinical_observations') IS NULL THEN false
       ELSE has_table_privilege('service_role', 'public.clinical_observations', 'INSERT') END AS service_role_can_insert_observations,
  CASE WHEN to_regclass('public.assessment_sessions') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.assessment_sessions', 'INSERT') END AS authenticated_can_create_sessions,
  CASE WHEN to_regclass('public.assessment_sessions') IS NULL THEN false
       ELSE has_table_privilege('service_role', 'public.assessment_sessions', 'SELECT') END AS service_role_can_read_sessions,
  CASE WHEN to_regclass('public.clinical_triage_rulesets') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_triage_rulesets', 'SELECT') END AS authenticated_can_read_rulesets,
  CASE WHEN to_regclass('public.clinical_triage_rulesets') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_triage_rulesets', 'INSERT')
         OR has_table_privilege('authenticated', 'public.clinical_triage_rulesets', 'UPDATE') END AS authenticated_can_write_rulesets,
  CASE WHEN to_regclass('public.clinical_triage_rulesets') IS NULL THEN false
       ELSE has_table_privilege('service_role', 'public.clinical_triage_rulesets', 'INSERT')
         AND has_table_privilege('service_role', 'public.clinical_triage_rulesets', 'UPDATE') END AS service_role_can_manage_rulesets,
  CASE WHEN to_regclass('public.clinical_triage_result_traces') IS NULL THEN false
       ELSE has_table_privilege('service_role', 'public.clinical_triage_result_traces', 'INSERT') END AS service_role_can_insert_trace,
  CASE WHEN to_regclass('public.clinical_triage_result_traces') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_triage_result_traces', 'SELECT') END AS authenticated_can_read_triage_traces,
  CASE WHEN to_regclass('public.clinical_triage_result_traces') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_triage_result_traces', 'INSERT')
         OR has_table_privilege('authenticated', 'public.clinical_triage_result_traces', 'UPDATE')
         OR has_table_privilege('authenticated', 'public.clinical_triage_result_traces', 'DELETE') END AS authenticated_can_write_triage_traces,
  CASE WHEN to_regclass('public.clinical_triage_result_traces') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_triage_result_traces', 'INSERT') END AS authenticated_can_insert_trace,
  CASE WHEN to_regclass('public.clinical_triage_ruleset_audit') IS NULL THEN false
       ELSE has_table_privilege('service_role', 'public.clinical_triage_ruleset_audit', 'INSERT') END AS service_role_can_insert_audit,
  CASE WHEN to_regclass('public.clinical_triage_ruleset_audit') IS NULL THEN false
       ELSE has_table_privilege('authenticated', 'public.clinical_triage_ruleset_audit', 'INSERT') END AS authenticated_can_insert_audit;
