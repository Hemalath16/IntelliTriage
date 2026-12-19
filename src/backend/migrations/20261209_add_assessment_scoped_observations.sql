-- IntelliTriage initial integration: observation history contract.
-- Review the target schema before running. This migration intentionally does
-- not add a UNIQUE constraint on (visit_id, observation_code).

DO $$
BEGIN
    IF to_regclass('public.clinical_observations') IS NULL THEN
        RAISE EXCEPTION 'public.clinical_observations must exist before this migration';
    END IF;
    IF to_regclass('public.visits') IS NULL THEN
        RAISE EXCEPTION 'public.visits must exist before this migration';
    END IF;
END
$$;

-- Nullable for backwards compatibility with older visit-level observation rows.
-- New API requests require a valid assessment_id.
ALTER TABLE public.clinical_observations
    ADD COLUMN IF NOT EXISTS assessment_id uuid;

CREATE INDEX IF NOT EXISTS idx_clinical_observations_visit_assessment_code_time
    ON public.clinical_observations
    (visit_id, assessment_id, observation_code, recorded_at DESC);

ALTER TABLE public.visits
    ADD COLUMN IF NOT EXISTS pregnancy_status text NOT NULL DEFAULT 'NOT_ASSESSED',
    ADD COLUMN IF NOT EXISTS pregnancy_evidence_source text NOT NULL DEFAULT 'UNKNOWN',
    ADD COLUMN IF NOT EXISTS pregnancy_assessed_at timestamptz,
    ADD COLUMN IF NOT EXISTS pregnancy_assessed_by uuid;

-- PostgREST table privileges are separate from RLS policies. Preserve the
-- existing row policies while ensuring clinical staff can issue the API calls.
REVOKE ALL ON TABLE public.clinical_observations FROM anon;
GRANT SELECT, INSERT ON TABLE public.clinical_observations TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.clinical_observations TO service_role;

COMMENT ON COLUMN public.clinical_observations.assessment_id IS
    'UUID identifying the assessment session; repeated observation_code values are allowed.';
COMMENT ON COLUMN public.visits.pregnancy_status IS
    'Visit-level pregnancy assessment status; NOT_ASSESSED is distinct from NOT_PREGNANT.';
