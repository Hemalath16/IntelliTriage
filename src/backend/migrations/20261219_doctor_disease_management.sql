-- Separate academic doctor-submitted diseases from SymbiPredict model classes.
-- No clinical route/approval data is created or changed by this migration.
DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL OR to_regclass('public.staff_profiles') IS NULL THEN
        RAISE EXCEPTION 'Required auth.users and staff_profiles tables must exist';
    END IF;
    IF to_regclass('public.demo_specialty_routes') IS NULL THEN
        RAISE EXCEPTION 'Required public.demo_specialty_routes table must exist';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.doctor_submitted_diseases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    disease_name text NOT NULL,
    normalized_name text NOT NULL UNIQUE,
    description text NOT NULL DEFAULT '',
    source_type text NOT NULL DEFAULT 'DOCTOR_SUBMITTED'
        CHECK (source_type = 'DOCTOR_SUBMITTED'),
    review_status text NOT NULL DEFAULT 'PENDING_REVIEW'
        CHECK (review_status IN ('PENDING_REVIEW', 'APPROVED', 'REJECTED')),
    department_requested text NOT NULL,
    created_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    reviewed_by uuid REFERENCES auth.users(id) ON DELETE RESTRICT,
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT doctor_disease_name_not_empty CHECK (length(btrim(disease_name)) BETWEEN 1 AND 160),
    CONSTRAINT doctor_disease_key_not_empty CHECK (length(btrim(normalized_name)) > 0),
    CONSTRAINT doctor_disease_department_not_empty CHECK (length(btrim(department_requested)) BETWEEN 1 AND 120),
    CONSTRAINT doctor_disease_review_audit CHECK (
        (review_status = 'PENDING_REVIEW' AND reviewed_by IS NULL AND reviewed_at IS NULL)
        OR (review_status IN ('APPROVED', 'REJECTED') AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    )
);
CREATE INDEX IF NOT EXISTS idx_doctor_submitted_diseases_review_status
    ON public.doctor_submitted_diseases (review_status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_doctor_submitted_diseases_created_by
    ON public.doctor_submitted_diseases (created_by, created_at DESC);

CREATE TABLE IF NOT EXISTS public.doctor_submitted_disease_symptoms (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    disease_id uuid NOT NULL REFERENCES public.doctor_submitted_diseases(id) ON DELETE CASCADE,
    symptom_name text NOT NULL,
    normalized_symptom_key text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT doctor_disease_symptom_not_empty CHECK (length(btrim(symptom_name)) BETWEEN 1 AND 120),
    CONSTRAINT doctor_disease_symptom_key_not_empty CHECK (length(btrim(normalized_symptom_key)) > 0),
    CONSTRAINT doctor_disease_symptom_unique UNIQUE (disease_id, normalized_symptom_key)
);
CREATE INDEX IF NOT EXISTS idx_doctor_submitted_disease_symptoms_disease
    ON public.doctor_submitted_disease_symptoms (disease_id);

ALTER TABLE public.doctor_submitted_diseases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctor_submitted_disease_symptoms ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.doctor_submitted_diseases FROM anon, authenticated;
REVOKE ALL ON TABLE public.doctor_submitted_disease_symptoms FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.doctor_submitted_diseases TO service_role;
GRANT SELECT, INSERT, DELETE ON TABLE public.doctor_submitted_disease_symptoms TO service_role;

-- Preserve all existing specialty mappings. New named-doctor mappings use the
-- same academic demo registry and optional FK to a reviewed submission.
ALTER TABLE public.demo_specialty_routes
    ALTER COLUMN presentation_key DROP NOT NULL,
    ADD COLUMN IF NOT EXISTS doctor_user_id uuid REFERENCES auth.users(id) ON DELETE RESTRICT,
    ADD COLUMN IF NOT EXISTS submitted_disease_id uuid REFERENCES public.doctor_submitted_diseases(id) ON DELETE RESTRICT;
ALTER TABLE public.demo_specialty_routes
    DROP CONSTRAINT IF EXISTS demo_route_unique_candidate_speciality_department;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.demo_specialty_routes'::regclass
          AND conname = 'demo_route_exactly_one_disease_reference'
    ) THEN
        ALTER TABLE public.demo_specialty_routes
            ADD CONSTRAINT demo_route_exactly_one_disease_reference CHECK (
                num_nonnulls(presentation_key, submitted_disease_id) = 1
            );
    END IF;
END
$$;
CREATE UNIQUE INDEX IF NOT EXISTS demo_route_legacy_candidate_unique
    ON public.demo_specialty_routes (presentation_key, speciality, department)
    WHERE doctor_user_id IS NULL AND submitted_disease_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS demo_route_named_model_disease_unique
    ON public.demo_specialty_routes (presentation_key, doctor_user_id)
    WHERE doctor_user_id IS NOT NULL AND submitted_disease_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS demo_route_named_submitted_disease_unique
    ON public.demo_specialty_routes (submitted_disease_id, doctor_user_id)
    WHERE submitted_disease_id IS NOT NULL AND doctor_user_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_demo_specialty_routes_doctor_active
    ON public.demo_specialty_routes (doctor_user_id, is_active);
COMMENT ON COLUMN public.demo_specialty_routes.created_by IS
    'Authenticated academic demo mapping creator; this is not clinical approval or a clinical approver record.';

COMMENT ON TABLE public.doctor_submitted_diseases IS
    'Academic doctor-submitted disease suggestions. These do not modify SymbiPredict classes or clinical routing approvals.';
COMMENT ON TABLE public.doctor_submitted_disease_symptoms IS
    'Symptoms submitted with academic disease suggestions, separate from patient assessment observations.';
