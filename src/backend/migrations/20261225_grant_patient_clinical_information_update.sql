-- Permit the authenticated PostgREST role to update only the three
-- patient-level clinical information columns. Existing RLS policies remain
-- responsible for deciding which patient rows an authenticated user may edit.
DO $$
DECLARE
    patient_rls_enabled boolean;
BEGIN
    SELECT c.relrowsecurity
      INTO patient_rls_enabled
      FROM pg_class c
      JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname = 'public'
       AND c.relname = 'patients'
       AND c.relkind IN ('r', 'p');

    IF patient_rls_enabled IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION
            'Refusing to grant patient clinical information updates because RLS is not enabled on public.patients';
    END IF;
END;
$$;

GRANT UPDATE (blood_group, height_cm, weight_kg)
    ON TABLE public.patients
    TO authenticated;
