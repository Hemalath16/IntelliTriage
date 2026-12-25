-- Permit authenticated staff to read only assignment rows within their
-- existing workflow scope. Assignment writes remain service-role only.
-- RLS was enabled by 20261211_nurse_routing_availability.sql and remains on.

GRANT SELECT ON TABLE public.doctor_assignments TO authenticated;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'doctor_assignments'
          AND policyname = 'doctor_assignments_scoped_staff_read'
    ) THEN
        CREATE POLICY doctor_assignments_scoped_staff_read
        ON public.doctor_assignments
        FOR SELECT
        TO authenticated
        USING (
            EXISTS (
                SELECT 1
                FROM public.user_roles ur
                WHERE ur.user_id = auth.uid()
                  AND (
                      ur.role = 'admin'
                      OR (ur.role = 'nurse' AND doctor_assignments.assigned_by = auth.uid())
                      OR (ur.role = 'doctor' AND doctor_assignments.doctor_user_id = auth.uid())
                  )
            )
        );
    END IF;
END;
$$;
