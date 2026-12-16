-- IntelliTriage Part 2: require doctor acceptance before reading a research prediction.
-- Query name: 20261216_DOCTOR_PREDICTION_READ_REQUIRES_ACCEPTANCE
-- Type: MUTATION. Apply only after 20261212_harden_disease_prediction_demo_access.sql.

DO $$
BEGIN
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION 'Required table public.doctor_assignments does not exist.';
    END IF;
    IF to_regclass('public.disease_prediction_demo_results') IS NULL THEN
        RAISE EXCEPTION 'Required table public.disease_prediction_demo_results does not exist.';
    END IF;
    IF to_regprocedure('public.can_doctor_access_prediction_visit(uuid,uuid,uuid,boolean)') IS NULL THEN
        RAISE EXCEPTION 'Required helper public.can_doctor_access_prediction_visit(uuid,uuid,uuid,boolean) is missing. Apply the existing prediction access migration first.';
    END IF;
END
$$;

-- Keep the existing function signature because the already-installed RLS policy
-- calls it with four arguments. Both prediction reads and feedback actions now
-- require an ACCEPTED or COMPLETED assignment.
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
          AND da.assignment_status IN ('ACCEPTED', 'COMPLETED')
    );
$$;

REVOKE ALL ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) FROM anon;
GRANT EXECUTE ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) TO authenticated;

COMMENT ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) IS
    'RLS helper: a doctor can read an assigned research prediction only after accepting the assignment; ACCEPTED and COMPLETED assignments are permitted.';