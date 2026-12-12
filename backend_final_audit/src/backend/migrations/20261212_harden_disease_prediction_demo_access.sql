-- Restrict research prediction reads to nurses and assigned doctors.
-- Nurses can see the nurse dashboard history. A doctor can see only visits
-- assigned to that doctor. Feedback remains a separate append-only record.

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

CREATE OR REPLACE FUNCTION public.can_doctor_access_prediction_visit(
    p_doctor_user_id uuid,
    p_patient_id uuid,
    p_visit_id uuid,
    p_feedback_action boolean DEFAULT false
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.doctor_assignments da
        WHERE da.doctor_user_id = p_doctor_user_id
          AND da.patient_id = p_patient_id
          AND da.visit_id = p_visit_id
          AND (
              (p_feedback_action = false AND da.assignment_status IN ('REQUESTED', 'ACCEPTED', 'COMPLETED'))
              OR
              (p_feedback_action = true AND da.assignment_status IN ('ACCEPTED', 'COMPLETED'))
          )
    );
$$;

REVOKE ALL ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) FROM anon;
GRANT EXECUTE ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) TO authenticated;

-- Replace the earlier broad SELECT policy.
DROP POLICY IF EXISTS ml_demo_select_clinical_staff ON public.disease_prediction_demo_results;
CREATE POLICY ml_demo_select_clinical_staff
ON public.disease_prediction_demo_results
FOR SELECT TO authenticated
USING (
    EXISTS (
        SELECT 1 FROM public.user_roles ur
        WHERE ur.user_id = auth.uid() AND lower(ur.role) = 'nurse'
    )
    OR public.can_doctor_access_prediction_visit(
        auth.uid(), patient_id, visit_id, false
    )
);

-- Prediction generation is a nurse workflow. Doctors only review and provide feedback.
DROP POLICY IF EXISTS ml_demo_insert_clinical_staff ON public.disease_prediction_demo_results;
CREATE POLICY ml_demo_insert_clinical_staff
ON public.disease_prediction_demo_results
FOR INSERT TO authenticated
WITH CHECK (
    created_by = auth.uid()
    AND mode = 'RESEARCH_ONLY'
    AND EXISTS (
        SELECT 1 FROM public.user_roles ur
        WHERE ur.user_id = auth.uid() AND lower(ur.role) = 'nurse'
    )
    AND EXISTS (
        SELECT 1 FROM public.visits v
        WHERE v.id = disease_prediction_demo_results.visit_id
          AND v.patient_id = disease_prediction_demo_results.patient_id
    )
);

COMMENT ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) IS
    'RLS helper: doctors can view assigned visits and submit feedback only after accepting the assignment.';
