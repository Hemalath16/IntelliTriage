
-- IntelliTriage: explicit assessment session lifecycle.
-- Draft sessions are NOT completed triage assessments.

CREATE TABLE IF NOT EXISTS public.assessment_sessions (
    id uuid PRIMARY KEY,
    patient_id uuid NOT NULL
        REFERENCES public.patients(id) ON DELETE RESTRICT,
    visit_id uuid NOT NULL
        REFERENCES public.visits(id) ON DELETE RESTRICT,
    created_by uuid NOT NULL
        REFERENCES auth.users(id) ON DELETE RESTRICT,
    session_status text NOT NULL DEFAULT 'OPEN'
        CHECK (session_status IN ('OPEN', 'CLOSED')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT assessment_sessions_id_patient_visit_unique
        UNIQUE (id, patient_id, visit_id)
);

CREATE INDEX IF NOT EXISTS idx_assessment_sessions_visit
    ON public.assessment_sessions(visit_id, created_at DESC);

ALTER TABLE public.assessment_sessions
    ENABLE ROW LEVEL SECURITY;

-- SQL-created tables may not inherit the API role grants configured for
-- Supabase's public schema. RLS policies alone do not grant table access.
REVOKE ALL ON TABLE public.assessment_sessions FROM anon;
GRANT SELECT, INSERT ON TABLE public.assessment_sessions TO authenticated;
-- Flask's service-role client checks an existing open session before it saves
-- a research prediction. It only needs SELECT on this table.
GRANT SELECT ON TABLE public.assessment_sessions TO service_role;

DROP POLICY IF EXISTS assessment_sessions_staff_read
    ON public.assessment_sessions;

CREATE POLICY assessment_sessions_staff_read
ON public.assessment_sessions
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

DROP POLICY IF EXISTS assessment_sessions_staff_insert
    ON public.assessment_sessions;

CREATE POLICY assessment_sessions_staff_insert
ON public.assessment_sessions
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

-- Link research predictions to their actual assessment session.
ALTER TABLE public.disease_prediction_demo_results
    ADD COLUMN IF NOT EXISTS assessment_session_id uuid
    REFERENCES public.assessment_sessions(id)
    ON DELETE RESTRICT;

-- Link doctor assignments to the session, while preserving
-- assessment_id for an actual saved clinical triage assessment.
ALTER TABLE public.doctor_assignments
    ADD COLUMN IF NOT EXISTS assessment_session_id uuid
    REFERENCES public.assessment_sessions(id)
    ON DELETE RESTRICT;

CREATE INDEX IF NOT EXISTS idx_prediction_demo_assessment_session
    ON public.disease_prediction_demo_results(assessment_session_id);

CREATE INDEX IF NOT EXISTS idx_doctor_assignments_assessment_session
    ON public.doctor_assignments(assessment_session_id);
