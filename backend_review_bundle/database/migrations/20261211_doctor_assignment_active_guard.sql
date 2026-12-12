-- IntelliTriage: enforce one outstanding doctor assignment per doctor.
-- Query name: 20261211_doctor_assignment_active_guard.sql
-- Run after 20261211_nurse_routing_availability.sql.
-- The partial unique index protects against concurrent request races.

DO $$
DECLARE
    duplicate_summary text;
BEGIN
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.doctor_assignments does not exist. Apply 20261211_nurse_routing_availability.sql first.';
    END IF;

    SELECT string_agg(
        doctor_user_id::text || ' (' || active_count::text || ' active assignments)',
        ', '
    )
    INTO duplicate_summary
    FROM (
        SELECT doctor_user_id, count(*) AS active_count
        FROM public.doctor_assignments
        WHERE assignment_status IN ('REQUESTED', 'ACCEPTED')
        GROUP BY doctor_user_id
        HAVING count(*) > 1
    ) duplicates;

    IF duplicate_summary IS NOT NULL THEN
        RAISE EXCEPTION
            'Cannot create the active-assignment guard because duplicate active doctor assignments already exist: %. Resolve these records before retrying.',
            duplicate_summary;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS
    uq_doctor_assignments_one_active_per_doctor
ON public.doctor_assignments (doctor_user_id)
WHERE assignment_status IN ('REQUESTED', 'ACCEPTED');

GRANT SELECT, INSERT, UPDATE
ON TABLE public.doctor_assignments
TO service_role;
