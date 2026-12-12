-- Doctor-only feedback for the separate research-only disease predictions.
-- This table does not alter existing triage urgency feedback.

DO $$
BEGIN
    IF to_regclass('public.disease_prediction_demo_results') IS NULL THEN
        RAISE EXCEPTION 'public.disease_prediction_demo_results must exist first';
    END IF;
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION 'public.doctor_assignments must exist first';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.disease_prediction_feedback (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    prediction_result_id uuid NOT NULL
        REFERENCES public.disease_prediction_demo_results(id) ON DELETE RESTRICT,
    patient_id uuid NOT NULL
        REFERENCES public.patients(id) ON DELETE RESTRICT,
    visit_id uuid NOT NULL
        REFERENCES public.visits(id) ON DELETE RESTRICT,
    assignment_id uuid NOT NULL
        REFERENCES public.doctor_assignments(id) ON DELETE RESTRICT,
    doctor_user_id uuid NOT NULL
        REFERENCES auth.users(id) ON DELETE RESTRICT,
    model_version text NOT NULL,
    feedback_status text NOT NULL
        CHECK (feedback_status IN ('CORRECT', 'PARTIALLY_CORRECT', 'INCORRECT')),
    confirmed_diagnosis text,
    feedback_notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT feedback_confirmed_diagnosis_required CHECK (
        feedback_status = 'CORRECT'
        OR (confirmed_diagnosis IS NOT NULL AND length(trim(confirmed_diagnosis)) > 0)
    )
);

CREATE INDEX IF NOT EXISTS idx_prediction_feedback_prediction_created
    ON public.disease_prediction_feedback(prediction_result_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_prediction_feedback_patient_visit
    ON public.disease_prediction_feedback(patient_id, visit_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_prediction_feedback_doctor_created
    ON public.disease_prediction_feedback(doctor_user_id, created_at DESC);

ALTER TABLE public.disease_prediction_feedback ENABLE ROW LEVEL SECURITY;

-- Nurse can view project prediction feedback. A doctor can view feedback
-- only for patients/visits assigned to that doctor.
DROP POLICY IF EXISTS disease_prediction_feedback_read ON public.disease_prediction_feedback;
CREATE POLICY disease_prediction_feedback_read
ON public.disease_prediction_feedback
FOR SELECT TO authenticated
USING (
    EXISTS (
        SELECT 1 FROM public.user_roles ur
        WHERE ur.user_id = auth.uid() AND lower(ur.role) = 'nurse'
    )
    OR (
        doctor_user_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM public.doctor_assignments da
            WHERE da.id = disease_prediction_feedback.assignment_id
              AND da.doctor_user_id = auth.uid()
              AND da.patient_id = disease_prediction_feedback.patient_id
              AND da.visit_id = disease_prediction_feedback.visit_id
        )
    )
);

DROP POLICY IF EXISTS disease_prediction_feedback_insert ON public.disease_prediction_feedback;
CREATE POLICY disease_prediction_feedback_insert
ON public.disease_prediction_feedback
FOR INSERT TO authenticated
WITH CHECK (
    doctor_user_id = auth.uid()
    AND EXISTS (
        SELECT 1 FROM public.user_roles ur
        WHERE ur.user_id = auth.uid() AND lower(ur.role) = 'doctor'
    )
    AND EXISTS (
        SELECT 1 FROM public.doctor_assignments da
        WHERE da.id = disease_prediction_feedback.assignment_id
          AND da.doctor_user_id = auth.uid()
          AND da.patient_id = disease_prediction_feedback.patient_id
          AND da.visit_id = disease_prediction_feedback.visit_id
          AND da.assignment_status IN ('ACCEPTED', 'COMPLETED')
    )
    AND EXISTS (
        SELECT 1 FROM public.disease_prediction_demo_results pr
        WHERE pr.id = disease_prediction_feedback.prediction_result_id
          AND pr.patient_id = disease_prediction_feedback.patient_id
          AND pr.visit_id = disease_prediction_feedback.visit_id
          AND pr.model_version = disease_prediction_feedback.model_version
    )
);

GRANT SELECT, INSERT ON public.disease_prediction_feedback TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.disease_prediction_feedback TO service_role;

COMMENT ON TABLE public.disease_prediction_feedback IS
    'Append-only doctor feedback for research-only disease prediction results. Not the same as triage urgency feedback and not automatically used for model training.';
