
-- ============================================================
-- INTELLITRIAGE DISEASE PREDICTION STORAGE
-- Predictions are separate from doctor feedback and decisions.
-- ============================================================

DO $$
BEGIN
    IF to_regclass('public.patients') IS NULL THEN
        RAISE EXCEPTION 'public.patients table is required';
    END IF;

    IF to_regclass('public.visits') IS NULL THEN
        RAISE EXCEPTION 'public.visits table is required';
    END IF;

    IF to_regclass('public.triage_assessments') IS NULL THEN
        RAISE EXCEPTION 'public.triage_assessments table is required';
    END IF;

    IF to_regclass('public.user_roles') IS NULL THEN
        RAISE EXCEPTION 'public.user_roles table is required';
    END IF;
END
$$;


-- ============================================================
-- 1. MODEL REGISTRY
--
-- A model starts as RESEARCH_ONLY.
-- It must not be used for clinical predictions until reviewed.
-- ============================================================

CREATE TABLE IF NOT EXISTS public.disease_prediction_model_registry (

    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    model_version text NOT NULL UNIQUE,

    artifact_sha256 text NOT NULL
        CHECK (length(artifact_sha256) = 64),

    feature_schema_version text NOT NULL,

    status text NOT NULL DEFAULT 'RESEARCH_ONLY'
        CHECK (
            status IN (
                'RESEARCH_ONLY',
                'CLINICALLY_APPROVED',
                'RETIRED'
            )
        ),

    approval_reference text,

    approved_by uuid REFERENCES auth.users(id),

    approved_at timestamptz,

    approval_notes text,

    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT disease_model_approval_consistency CHECK (
        (
            status = 'CLINICALLY_APPROVED'
            AND approval_reference IS NOT NULL
            AND approved_by IS NOT NULL
            AND approved_at IS NOT NULL
        )
        OR
        (
            status <> 'CLINICALLY_APPROVED'
        )
    )
);


-- ============================================================
-- 2. PATIENT-SPECIFIC PREDICTION RESULTS
--
-- One record belongs to:
-- patient_id + visit_id + assessment_id + model_version
-- ============================================================

CREATE TABLE IF NOT EXISTS public.disease_prediction_results (

    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    patient_id uuid NOT NULL
        REFERENCES public.patients(id)
        ON DELETE RESTRICT,

    visit_id uuid NOT NULL
        REFERENCES public.visits(id)
        ON DELETE RESTRICT,

    assessment_id uuid NOT NULL
        REFERENCES public.triage_assessments(id)
        ON DELETE RESTRICT,

    model_version text NOT NULL
        REFERENCES public.disease_prediction_model_registry(model_version)
        ON DELETE RESTRICT,

    feature_schema_version text NOT NULL,

    prediction_output jsonb NOT NULL
        CHECK (jsonb_typeof(prediction_output) = 'array'),

    artifact_sha256 text NOT NULL
        CHECK (length(artifact_sha256) = 64),

    created_by uuid NOT NULL
        REFERENCES auth.users(id),

    created_at timestamptz NOT NULL DEFAULT now()
);


-- ============================================================
-- 3. INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_disease_prediction_patient
    ON public.disease_prediction_results(patient_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_disease_prediction_visit
    ON public.disease_prediction_results(visit_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_disease_prediction_assessment
    ON public.disease_prediction_results(assessment_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_disease_prediction_model
    ON public.disease_prediction_results(model_version);


-- ============================================================
-- 4. ROW LEVEL SECURITY
-- ============================================================

ALTER TABLE public.disease_prediction_model_registry
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.disease_prediction_results
    ENABLE ROW LEVEL SECURITY;


-- Nurses and doctors may read model registry information.
DROP POLICY IF EXISTS disease_model_registry_read
    ON public.disease_prediction_model_registry;

CREATE POLICY disease_model_registry_read
ON public.disease_prediction_model_registry
FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role IN ('nurse', 'doctor', 'admin')
    )
);


-- Nurses and doctors may read prediction results.
DROP POLICY IF EXISTS disease_prediction_results_read
    ON public.disease_prediction_results;

CREATE POLICY disease_prediction_results_read
ON public.disease_prediction_results
FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role IN ('nurse', 'doctor')
    )
);


-- Nurses and doctors may insert their prediction run records.
DROP POLICY IF EXISTS disease_prediction_results_insert
    ON public.disease_prediction_results;

CREATE POLICY disease_prediction_results_insert
ON public.disease_prediction_results
FOR INSERT
TO authenticated
WITH CHECK (
    created_by = auth.uid()
    AND EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role IN ('nurse', 'doctor')
    )
);


COMMENT ON TABLE public.disease_prediction_results IS
'Patient-specific model output. This table is not a final diagnosis or triage urgency decision.';

COMMENT ON COLUMN public.disease_prediction_results.prediction_output IS
'Ordered list of model candidate labels and model scores for the linked assessment.';

COMMENT ON TABLE public.disease_prediction_model_registry IS
'Model version, artifact hash and clinical approval status. Research-only models cannot run in the clinical prediction API.';
