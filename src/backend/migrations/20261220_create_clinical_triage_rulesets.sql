-- Versioned clinical triage ruleset registry. Creating a registry does not
-- approve or activate any protocol.
CREATE TABLE IF NOT EXISTS public.clinical_triage_rulesets (
    ruleset_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    protocol_name text NOT NULL,
    protocol_version text NOT NULL,
    status text NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT','PENDING_REVIEW','APPROVED','REJECTED','INACTIVE')),
    approval_reference text,
    approved_by uuid REFERENCES auth.users(id) ON DELETE RESTRICT,
    approved_at timestamptz,
    is_active boolean NOT NULL DEFAULT false,
    protocol_source text NOT NULL,
    ruleset_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT clinical_triage_rulesets_protocol_version_unique UNIQUE(protocol_name, protocol_version),
    CONSTRAINT clinical_triage_rulesets_approval_consistent CHECK (
      (status = 'APPROVED' AND approval_reference IS NOT NULL AND approved_by IS NOT NULL AND approved_at IS NOT NULL)
      OR status <> 'APPROVED'
    ),
    CONSTRAINT clinical_triage_rulesets_active_approved CHECK (NOT is_active OR status = 'APPROVED')
);
CREATE UNIQUE INDEX IF NOT EXISTS clinical_triage_rulesets_one_active_per_protocol
    ON public.clinical_triage_rulesets(protocol_name) WHERE is_active;
CREATE INDEX IF NOT EXISTS clinical_triage_rulesets_status_idx
    ON public.clinical_triage_rulesets(status, is_active);
ALTER TABLE public.clinical_triage_rulesets ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.clinical_triage_rulesets FROM anon;
GRANT SELECT ON public.clinical_triage_rulesets TO authenticated, service_role;
GRANT INSERT, UPDATE ON public.clinical_triage_rulesets TO service_role;
CREATE TABLE IF NOT EXISTS public.clinical_triage_ruleset_audit (
    audit_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ruleset_id uuid NOT NULL REFERENCES public.clinical_triage_rulesets(ruleset_id) ON DELETE RESTRICT,
    actor_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    action text NOT NULL CHECK (action IN ('APPROVED','REJECTED','ACTIVATED','DEACTIVATED')),
    approval_reference text,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    details jsonb NOT NULL DEFAULT '{}'::jsonb
);
ALTER TABLE public.clinical_triage_ruleset_audit ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.clinical_triage_ruleset_audit FROM anon, authenticated;
GRANT SELECT, INSERT ON public.clinical_triage_ruleset_audit TO service_role;

-- Append-only triage evaluation trace; does not alter triage_assessments.
CREATE TABLE IF NOT EXISTS public.clinical_triage_result_traces (
    trace_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id uuid NOT NULL REFERENCES public.patients(id) ON DELETE RESTRICT,
    visit_id uuid NOT NULL REFERENCES public.visits(id) ON DELETE RESTRICT,
    assessment_session_id uuid NOT NULL REFERENCES public.assessment_sessions(id) ON DELETE RESTRICT,
    assessment_at timestamptz NOT NULL,
    ruleset_id uuid REFERENCES public.clinical_triage_rulesets(ruleset_id) ON DELETE RESTRICT,
    protocol_name text,
    protocol_version text,
    approval_reference text,
    evaluator_status text NOT NULL,
    evaluated_at timestamptz NOT NULL DEFAULT now(),
    classification_status text NOT NULL DEFAULT 'PENDING_CLINICAL_APPROVAL',
    evaluator_result jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS clinical_triage_result_traces_session_idx
    ON public.clinical_triage_result_traces(assessment_session_id, evaluated_at DESC);
ALTER TABLE public.clinical_triage_result_traces ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.clinical_triage_result_traces FROM anon, authenticated;
GRANT SELECT, INSERT ON public.clinical_triage_result_traces TO service_role;
CREATE OR REPLACE FUNCTION public.reject_clinical_triage_trace_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Clinical triage result traces are append-only';
END; $$;
REVOKE ALL ON FUNCTION public.reject_clinical_triage_trace_mutation() FROM PUBLIC, anon, authenticated, service_role;
DROP TRIGGER IF EXISTS clinical_triage_result_traces_append_only ON public.clinical_triage_result_traces;
CREATE TRIGGER clinical_triage_result_traces_append_only
  BEFORE UPDATE OR DELETE ON public.clinical_triage_result_traces
  FOR EACH ROW EXECUTE FUNCTION public.reject_clinical_triage_trace_mutation();

-- Atomic activation and audit. The partial unique index also guards concurrent
-- activation for the same protocol.
CREATE OR REPLACE FUNCTION public.activate_clinical_triage_ruleset(p_ruleset_id uuid, p_actor_id uuid)
RETURNS public.clinical_triage_rulesets LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE target public.clinical_triage_rulesets%ROWTYPE;
BEGIN
  SELECT * INTO target FROM public.clinical_triage_rulesets WHERE ruleset_id = p_ruleset_id FOR UPDATE;
  IF NOT FOUND OR target.status <> 'APPROVED' OR target.approval_reference IS NULL
     OR target.approved_by IS NULL OR target.approved_at IS NULL OR target.protocol_source IS NULL
     OR target.protocol_version IS NULL OR target.protocol_name IS NULL THEN
    RAISE EXCEPTION 'Ruleset is not completely approved';
  END IF;
  UPDATE public.clinical_triage_rulesets SET is_active = false, updated_at = now()
    WHERE protocol_name = target.protocol_name AND is_active;
  UPDATE public.clinical_triage_rulesets SET is_active = true, updated_at = now()
    WHERE ruleset_id = p_ruleset_id RETURNING * INTO target;
  INSERT INTO public.clinical_triage_ruleset_audit(ruleset_id, actor_id, action)
    VALUES (p_ruleset_id, p_actor_id, 'ACTIVATED');
  RETURN target;
END; $$;
REVOKE ALL ON FUNCTION public.activate_clinical_triage_ruleset(uuid, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.activate_clinical_triage_ruleset(uuid, uuid) TO service_role;

CREATE OR REPLACE FUNCTION public.approve_clinical_triage_ruleset(
  p_ruleset_id uuid, p_actor_id uuid, p_approval_reference text, p_approved_at timestamptz
) RETURNS public.clinical_triage_rulesets
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE target public.clinical_triage_rulesets%ROWTYPE;
BEGIN
  IF p_approval_reference IS NULL OR length(btrim(p_approval_reference)) = 0 THEN
    RAISE EXCEPTION 'Approval reference is required';
  END IF;
  SELECT * INTO target FROM public.clinical_triage_rulesets WHERE ruleset_id = p_ruleset_id FOR UPDATE;
  IF NOT FOUND OR target.status <> 'PENDING_REVIEW'
     OR target.protocol_name IS NULL OR target.protocol_version IS NULL
     OR target.protocol_source IS NULL OR target.ruleset_payload = '{}'::jsonb THEN
    RAISE EXCEPTION 'Ruleset is not a complete pending version';
  END IF;
  UPDATE public.clinical_triage_rulesets SET status='APPROVED',
    approval_reference=btrim(p_approval_reference), approved_by=p_actor_id,
    approved_at=p_approved_at, updated_at=now()
    WHERE ruleset_id=p_ruleset_id RETURNING * INTO target;
  INSERT INTO public.clinical_triage_ruleset_audit(ruleset_id, actor_id, action, approval_reference)
    VALUES (p_ruleset_id, p_actor_id, 'APPROVED', btrim(p_approval_reference));
  RETURN target;
END; $$;
REVOKE ALL ON FUNCTION public.approve_clinical_triage_ruleset(uuid, uuid, text, timestamptz) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.approve_clinical_triage_ruleset(uuid, uuid, text, timestamptz) TO service_role;
DROP POLICY IF EXISTS clinical_triage_rulesets_staff_read ON public.clinical_triage_rulesets;
CREATE POLICY clinical_triage_rulesets_staff_read ON public.clinical_triage_rulesets
  FOR SELECT TO authenticated USING (EXISTS (
    SELECT 1 FROM public.user_roles ur WHERE ur.user_id = auth.uid()
      AND ur.role IN ('nurse','doctor','admin')
  ));
