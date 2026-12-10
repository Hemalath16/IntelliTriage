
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
