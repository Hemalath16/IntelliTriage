-- Read-only Supabase SQL Editor checklist for Clinical Triage dependencies.
-- Run after applying the ordered migrations listed in the repository.
-- This script creates, updates, or deletes no data or schema objects.

WITH required_tables(object_name, relation_name) AS (
    VALUES
      ('assessment_sessions', 'public.assessment_sessions'),
      ('patient_symptoms', 'public.patient_symptoms'),
      ('vital_signs', 'public.vital_signs'),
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
      ('vital_signs', 'assessment_session_id'),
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
      'assessment_sessions', 'patient_symptoms', 'vital_signs',
      'clinical_triage_rulesets', 'clinical_triage_ruleset_audit',
      'clinical_triage_result_traces'
  )
ORDER BY c.relname;

SELECT schemaname, tablename, policyname, roles, cmd
FROM pg_policies
WHERE schemaname = 'public'
  AND tablename IN (
      'assessment_sessions', 'patient_symptoms', 'vital_signs',
      'clinical_triage_rulesets', 'clinical_triage_ruleset_audit',
      'clinical_triage_result_traces'
  )
ORDER BY tablename, policyname;

SELECT indexname, tablename, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN (
      'assessment_sessions', 'patient_symptoms', 'vital_signs',
      'clinical_triage_rulesets', 'clinical_triage_ruleset_audit',
      'clinical_triage_result_traces'
  )
ORDER BY tablename, indexname;

SELECT conrelid::regclass AS table_name, conname, contype,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace
  AND conrelid::regclass::text IN (
      'patient_symptoms', 'vital_signs', 'clinical_triage_rulesets',
      'clinical_triage_ruleset_audit', 'clinical_triage_result_traces'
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
ORDER BY function_name::text;

SELECT t.tgname AS trigger_name, t.tgrelid::regclass AS table_name,
       pg_get_triggerdef(t.oid) AS definition
FROM pg_trigger t
WHERE NOT t.tgisinternal
  AND t.tgrelid = to_regclass('public.clinical_triage_result_traces')
ORDER BY t.tgname;

SELECT
  has_table_privilege('service_role', 'public.clinical_triage_result_traces', 'INSERT') AS service_role_can_insert_trace,
  has_table_privilege('authenticated', 'public.clinical_triage_result_traces', 'INSERT') AS authenticated_can_insert_trace,
  has_table_privilege('service_role', 'public.clinical_triage_ruleset_audit', 'INSERT') AS service_role_can_insert_audit,
  has_table_privilege('authenticated', 'public.clinical_triage_ruleset_audit', 'INSERT') AS authenticated_can_insert_audit;
