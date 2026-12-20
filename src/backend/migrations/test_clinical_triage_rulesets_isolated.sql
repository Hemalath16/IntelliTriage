-- Supabase SQL Editor compatible verification for the triage ruleset migration.
-- RUN ONLY in a disposable Supabase project. All test writes are inside the
-- explicit transaction below and are rolled back at the end.
-- Apply 20261218_create_assessment_sessions.sql, then
-- 20261220_create_clinical_triage_rulesets.sql, then
-- 20261221_scope_symptoms_and_vitals_to_assessment_sessions.sql first.
--
-- Before running, replace the four UUID values and the confirmation text below
-- with IDs that exist ONLY in that disposable project. Required relationships:
-- actor_id -> auth.users; patient_id -> patients; visit_id -> visits;
-- session_id -> assessment_sessions and must reference the supplied patient/visit.
-- This file contains standard PostgreSQL SQL only (no psql backslash commands).

BEGIN;

DO $$
DECLARE
  -- REQUIRED: replace placeholders with disposable-project fixture IDs.
  v_actor_id uuid := NULL;
  v_patient_id uuid := NULL;
  v_visit_id uuid := NULL;
  v_session_id uuid := NULL;
  disposable_confirmation text := 'REPLACE_WITH_I_CONFIRM_DISPOSABLE_PROJECT';

  v_ruleset_id uuid;
  v_second_ruleset_id uuid;
  v_inserted_trace_id uuid;
  approved_row public.clinical_triage_rulesets%ROWTYPE;
  rejected boolean;
  active_count integer;
  rls_enabled boolean;
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema='public' AND table_name='patient_symptoms'
      AND column_name='assessment_session_id'
  ) OR NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema='public' AND table_name='vital_signs'
      AND column_name='assessment_session_id'
  ) THEN
    RAISE EXCEPTION 'Assessment-scoped symptom and vital columns are missing; apply the 20261221 migration';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid='public.patient_symptoms'::regclass
      AND conname='patient_symptoms_session_visit_fk'
  ) OR NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid='public.vital_signs'::regclass
      AND conname='vital_signs_session_visit_fk'
  ) THEN
    RAISE EXCEPTION 'Assessment-session visit foreign keys are missing';
  END IF;

  -- Fail closed until the operator deliberately edits this guard and supplies
  -- actual isolated fixture IDs. Do not use production identifiers.
  IF disposable_confirmation <> 'I_CONFIRM_THIS_IS_A_DISPOSABLE_TEST_PROJECT' THEN
    RAISE EXCEPTION 'Set the disposable-project confirmation before running';
  END IF;
  IF v_actor_id IS NULL OR v_patient_id IS NULL OR v_visit_id IS NULL OR v_session_id IS NULL THEN
    RAISE EXCEPTION 'Replace all four NULL fixture UUIDs with disposable-project IDs';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM auth.users WHERE id = v_actor_id) THEN
    RAISE EXCEPTION 'Disposable actor_id was not found in auth.users';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM public.patients WHERE id = v_patient_id) THEN
    RAISE EXCEPTION 'Disposable patient_id was not found';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM public.visits WHERE id = v_visit_id AND public.visits.patient_id = v_patient_id) THEN
    RAISE EXCEPTION 'Disposable visit_id does not belong to patient_id';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.assessment_sessions
    WHERE id = v_session_id AND assessment_sessions.patient_id = v_patient_id AND assessment_sessions.visit_id = v_visit_id
  ) THEN
    RAISE EXCEPTION 'Disposable session_id does not belong to the supplied patient and visit';
  END IF;

  -- Confirm RLS is enabled and privileged RPC permissions are scoped correctly.
  SELECT c.relrowsecurity INTO rls_enabled FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname='public' AND c.relname='clinical_triage_rulesets';
  IF rls_enabled IS DISTINCT FROM true THEN RAISE EXCEPTION 'Ruleset registry RLS is not enabled'; END IF;
  SELECT c.relrowsecurity INTO rls_enabled FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname='public' AND c.relname='clinical_triage_ruleset_audit';
  IF rls_enabled IS DISTINCT FROM true THEN RAISE EXCEPTION 'Ruleset audit RLS is not enabled'; END IF;
  SELECT c.relrowsecurity INTO rls_enabled FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname='public' AND c.relname='clinical_triage_result_traces';
  IF rls_enabled IS DISTINCT FROM true THEN RAISE EXCEPTION 'Result trace RLS is not enabled'; END IF;
  IF NOT has_function_privilege('service_role', 'public.approve_clinical_triage_ruleset(uuid,uuid,text,timestamp with time zone)', 'EXECUTE')
     OR has_function_privilege('authenticated', 'public.approve_clinical_triage_ruleset(uuid,uuid,text,timestamp with time zone)', 'EXECUTE') THEN
    RAISE EXCEPTION 'Approval RPC execute permissions are incorrect';
  END IF;
  IF NOT has_function_privilege('service_role', 'public.activate_clinical_triage_ruleset(uuid,uuid)', 'EXECUTE')
     OR has_function_privilege('authenticated', 'public.activate_clinical_triage_ruleset(uuid,uuid)', 'EXECUTE') THEN
    RAISE EXCEPTION 'Activation RPC execute permissions are incorrect';
  END IF;

  -- Avoid colliding with any prior fixture or real ruleset.
  IF EXISTS (SELECT 1 FROM public.clinical_triage_rulesets WHERE protocol_name='TEST-ONLY-TRIAGE-SQL-EDITOR') THEN
    RAISE EXCEPTION 'Test protocol label already exists; use a clean disposable database';
  END IF;

  -- Registry creation and invalid approval metadata constraint.
  INSERT INTO public.clinical_triage_rulesets(protocol_name,protocol_version,protocol_source,ruleset_payload)
  VALUES ('TEST-ONLY-TRIAGE-SQL-EDITOR','TEST-V1','synthetic SQL test source','{"test_only":true}'::jsonb)
  RETURNING clinical_triage_rulesets.ruleset_id INTO v_ruleset_id;

  rejected := false;
  BEGIN
    UPDATE public.clinical_triage_rulesets SET status='APPROVED' WHERE clinical_triage_rulesets.ruleset_id=v_ruleset_id;
  EXCEPTION WHEN check_violation THEN rejected := true;
  END;
  IF NOT rejected THEN RAISE EXCEPTION 'Approval constraint did not reject missing metadata'; END IF;

  -- Draft activation must be rejected.
  rejected := false;
  BEGIN
    PERFORM public.activate_clinical_triage_ruleset(v_ruleset_id, v_actor_id);
  EXCEPTION WHEN raise_exception THEN rejected := true;
  END;
  IF NOT rejected THEN RAISE EXCEPTION 'Draft activation unexpectedly succeeded'; END IF;

  -- Approval RPC and its audit insert must succeed together.
  UPDATE public.clinical_triage_rulesets SET status='PENDING_REVIEW'
    WHERE clinical_triage_rulesets.ruleset_id=v_ruleset_id;
  approved_row := public.approve_clinical_triage_ruleset(
    v_ruleset_id, v_actor_id, 'TEST-ONLY-APPROVAL-REFERENCE', now());
  IF approved_row.status <> 'APPROVED' OR approved_row.approved_by <> v_actor_id
     OR approved_row.approval_reference <> 'TEST-ONLY-APPROVAL-REFERENCE'
     OR approved_row.approved_at IS NULL THEN
    RAISE EXCEPTION 'Approval metadata mismatch';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM public.clinical_triage_ruleset_audit
      WHERE clinical_triage_ruleset_audit.ruleset_id=v_ruleset_id
        AND action='APPROVED' AND clinical_triage_ruleset_audit.actor_id=v_actor_id
        AND approval_reference='TEST-ONLY-APPROVAL-REFERENCE') THEN
    RAISE EXCEPTION 'Approval audit row missing or inconsistent';
  END IF;

  -- Activation RPC and audit. Activating another version must leave exactly
  -- one active version for this protocol (the RPC deactivates the prior one).
  PERFORM public.activate_clinical_triage_ruleset(v_ruleset_id, v_actor_id);
  INSERT INTO public.clinical_triage_rulesets(protocol_name,protocol_version,protocol_source,ruleset_payload,status,approval_reference,approved_by,approved_at)
  VALUES ('TEST-ONLY-TRIAGE-SQL-EDITOR','TEST-V2','synthetic SQL test source','{"test_only":true}'::jsonb,
    'APPROVED','TEST-ONLY-APPROVAL-REFERENCE-V2',v_actor_id,now())
  RETURNING clinical_triage_rulesets.ruleset_id INTO v_second_ruleset_id;
  PERFORM public.activate_clinical_triage_ruleset(v_second_ruleset_id, v_actor_id);
  SELECT count(*) INTO active_count FROM public.clinical_triage_rulesets
    WHERE protocol_name='TEST-ONLY-TRIAGE-SQL-EDITOR' AND is_active;
  IF active_count <> 1 THEN RAISE EXCEPTION 'Unique active protocol version was violated'; END IF;
  IF NOT EXISTS (SELECT 1 FROM public.clinical_triage_ruleset_audit
      WHERE clinical_triage_ruleset_audit.ruleset_id=v_ruleset_id AND action='ACTIVATED')
     OR NOT EXISTS (SELECT 1 FROM public.clinical_triage_ruleset_audit
      WHERE clinical_triage_ruleset_audit.ruleset_id=v_second_ruleset_id AND action='ACTIVATED') THEN
    RAISE EXCEPTION 'Activation audit row missing';
  END IF;

  -- Trace insertion with actual disposable patient/visit/session FKs.
  INSERT INTO public.clinical_triage_result_traces(
    patient_id,visit_id,assessment_session_id,assessment_at,evaluator_status,evaluator_result)
  VALUES (v_patient_id,v_visit_id,v_session_id,now(),'TEST_ONLY','{"test_only":true}'::jsonb)
  RETURNING clinical_triage_result_traces.trace_id INTO v_inserted_trace_id;

  -- Append-only update and delete checks. Catch only the trigger's known error.
  rejected := false;
  BEGIN
    UPDATE public.clinical_triage_result_traces t SET evaluator_status='MUTATED'
      WHERE t.trace_id=v_inserted_trace_id;
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'Clinical triage result traces are append-only%' THEN rejected := true; ELSE RAISE; END IF;
  END;
  IF NOT rejected THEN RAISE EXCEPTION 'Trace update unexpectedly succeeded'; END IF;
  rejected := false;
  BEGIN
    DELETE FROM public.clinical_triage_result_traces t WHERE t.trace_id=v_inserted_trace_id;
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'Clinical triage result traces are append-only%' THEN rejected := true; ELSE RAISE; END IF;
  END;
  IF NOT rejected THEN RAISE EXCEPTION 'Trace delete unexpectedly succeeded'; END IF;
END
$$;

-- All registry, audit and trace writes above are test-only and are discarded.
ROLLBACK;

-- Supabase SQL Editor will show 0 rows after successful rollback.
SELECT count(*) AS test_rows_remaining
FROM public.clinical_triage_rulesets
WHERE protocol_name='TEST-ONLY-TRIAGE-SQL-EDITOR';
