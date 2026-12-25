
SELECT
    table_name
FROM information_schema.tables
WHERE table_schema = 'public'
AND table_name IN (
    'doctor_schedules',
    'doctor_availability',
    'doctor_availability_events',
    'clinical_specialty_routes',
    'doctor_assignments'
)
ORDER BY table_name;

-- Assignment dashboard access must remain SELECT-only for authenticated staff;
-- the row-level policy is reported separately so its scope can be reviewed.
SELECT
    has_table_privilege(
        'authenticated',
        'public.doctor_assignments',
        'SELECT'
    ) AS authenticated_can_select_assignments,
    has_table_privilege(
        'authenticated',
        'public.doctor_assignments',
        'INSERT'
    ) AS authenticated_can_insert_assignments,
    has_table_privilege(
        'authenticated',
        'public.doctor_assignments',
        'UPDATE'
    ) AS authenticated_can_update_assignments,
    has_table_privilege(
        'authenticated',
        'public.doctor_assignments',
        'DELETE'
    ) AS authenticated_can_delete_assignments;

SELECT policyname, roles, cmd, qual
FROM pg_policies
WHERE schemaname = 'public'
  AND tablename = 'doctor_assignments'
ORDER BY policyname;


SELECT
    table_name,
    has_table_privilege(
        'service_role',
        'public.' || table_name,
        'SELECT'
    ) AS service_role_can_read
FROM information_schema.tables
WHERE table_schema = 'public'
AND table_name IN (
    'patients',
    'visits',
    'staff_profiles',
    'user_roles',
    'doctor_schedules',
    'doctor_availability',
    'doctor_availability_events',
    'clinical_specialty_routes',
    'doctor_assignments'
)
ORDER BY table_name;
