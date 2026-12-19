-- The assigned-doctor clinical-record endpoint reads prior feedback only
-- after it has verified that the caller owns an accepted assignment.
-- Keep this legacy history table readable by the backend service role without
-- exposing it directly to anon or authenticated clients.
DO $$
BEGIN
    IF to_regclass('public.doctor_feedback_history') IS NOT NULL THEN
        EXECUTE 'GRANT SELECT ON TABLE public.doctor_feedback_history TO service_role';
    END IF;
END
$$;
