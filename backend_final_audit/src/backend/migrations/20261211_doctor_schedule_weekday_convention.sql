-- IntelliTriage doctor schedule weekday convention correction.
-- The existing React schedule form and Python availability service use:
-- Monday=0, Tuesday=1, Wednesday=2, Thursday=3,
-- Friday=4, Saturday=5, Sunday=6.
-- This updates documentation only; it does not alter stored schedule rows.

COMMENT ON COLUMN public.doctor_schedules.day_of_week IS
    'Python/frontend weekday numbering: Monday=0, Tuesday=1, Wednesday=2, Thursday=3, Friday=4, Saturday=5, Sunday=6.';
