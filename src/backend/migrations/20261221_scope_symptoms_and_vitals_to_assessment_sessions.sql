-- Add explicit assessment-session ownership to symptom and vital records.
-- Existing rows remain NULL and are never attributed to a new assessment.
-- Apply only after 20261218_create_assessment_sessions.sql.
BEGIN;

DO $$
BEGIN
    IF to_regclass('public.assessment_sessions') IS NULL
       OR to_regclass('public.patient_symptoms') IS NULL
       OR to_regclass('public.vital_signs') IS NULL THEN
        RAISE EXCEPTION 'Required assessment_sessions, patient_symptoms, or vital_signs table is missing';
    END IF;
END;
$$;

ALTER TABLE public.patient_symptoms
    ADD COLUMN IF NOT EXISTS assessment_session_id uuid;

ALTER TABLE public.vital_signs
    ADD COLUMN IF NOT EXISTS assessment_session_id uuid;

-- The visit component prevents a row from pointing at a session from another visit.
CREATE UNIQUE INDEX IF NOT EXISTS uq_assessment_sessions_id_visit
    ON public.assessment_sessions(id, visit_id);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.patient_symptoms'::regclass
          AND conname = 'patient_symptoms_session_visit_fk'
    ) THEN
        ALTER TABLE public.patient_symptoms
            ADD CONSTRAINT patient_symptoms_session_visit_fk
            FOREIGN KEY (assessment_session_id, visit_id)
            REFERENCES public.assessment_sessions(id, visit_id)
            ON DELETE RESTRICT;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.vital_signs'::regclass
          AND conname = 'vital_signs_session_visit_fk'
    ) THEN
        ALTER TABLE public.vital_signs
            ADD CONSTRAINT vital_signs_session_visit_fk
            FOREIGN KEY (assessment_session_id, visit_id)
            REFERENCES public.assessment_sessions(id, visit_id)
            ON DELETE RESTRICT;
    END IF;
END;
$$;

CREATE INDEX IF NOT EXISTS idx_patient_symptoms_assessment_session
    ON public.patient_symptoms(assessment_session_id)
    WHERE assessment_session_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_vital_signs_assessment_session
    ON public.vital_signs(assessment_session_id, recorded_at DESC)
    WHERE assessment_session_id IS NOT NULL;

NOTIFY pgrst, 'reload schema';
COMMIT;
