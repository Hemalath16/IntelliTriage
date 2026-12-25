-- Allow authenticated clinical staff to read provisional trace rows through
-- the nurse dashboard. RLS remains enabled and the policy requires both an
-- authorized role and an exact patient/visit/session relationship.
-- Trace rows remain append-only; no write privileges are granted here.

GRANT SELECT ON TABLE public.clinical_triage_result_traces TO authenticated;

DROP POLICY IF EXISTS clinical_triage_result_traces_staff_read
    ON public.clinical_triage_result_traces;

CREATE POLICY clinical_triage_result_traces_staff_read
ON public.clinical_triage_result_traces
FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role IN ('nurse', 'admin')
    )
    AND EXISTS (
        SELECT 1
        FROM public.assessment_sessions s
        WHERE s.id = clinical_triage_result_traces.assessment_session_id
          AND s.patient_id = clinical_triage_result_traces.patient_id
          AND s.visit_id = clinical_triage_result_traces.visit_id
    )
);
