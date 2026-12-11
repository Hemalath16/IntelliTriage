
-- ============================================================
-- INTELLITRIAGE
-- Nurse Workflow, Doctor Availability and Speciality Routing
-- Migration: 20261211_nurse_routing_availability.sql
--
-- No clinical speciality routes are automatically approved.
-- A qualified clinical supervisor must approve each route.
-- ============================================================


-- ------------------------------------------------------------
-- 0. VERIFY EXISTING TABLES
-- ------------------------------------------------------------

DO $$
BEGIN
    IF to_regclass('public.patients') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.patients does not exist';
    END IF;

    IF to_regclass('public.visits') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.visits does not exist';
    END IF;

    IF to_regclass('public.staff_profiles') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.staff_profiles does not exist';
    END IF;

    IF to_regclass('public.user_roles') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.user_roles does not exist';
    END IF;

    IF to_regclass('auth.users') IS NULL THEN
        RAISE EXCEPTION
            'Required Supabase Auth table auth.users does not exist';
    END IF;
END
$$;


-- ------------------------------------------------------------
-- 1. DOCTOR SCHEDULES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.doctor_schedules (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    doctor_user_id uuid NOT NULL
        REFERENCES auth.users(id) ON DELETE CASCADE,

    -- React/Python convention:
    -- Monday = 0, Tuesday = 1, ... Sunday = 6.
    day_of_week smallint NOT NULL
        CHECK (day_of_week BETWEEN 0 AND 6),

    start_time time NOT NULL,
    end_time time NOT NULL,

    timezone text NOT NULL DEFAULT 'Asia/Kolkata',

    is_active boolean NOT NULL DEFAULT true,

    created_by uuid
        REFERENCES auth.users(id) ON DELETE SET NULL,

    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT doctor_schedule_time_range
        CHECK (start_time <> end_time),

    CONSTRAINT doctor_schedule_timezone_not_empty
        CHECK (length(trim(timezone)) > 0)
);


CREATE INDEX IF NOT EXISTS
    idx_doctor_schedules_doctor_day_active
ON public.doctor_schedules (
    doctor_user_id,
    day_of_week,
    is_active
);


-- ------------------------------------------------------------
-- 2. CURRENT DOCTOR AVAILABILITY
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.doctor_availability (
    doctor_user_id uuid PRIMARY KEY
        REFERENCES auth.users(id) ON DELETE CASCADE,

    availability_status text NOT NULL
        DEFAULT 'STATUS_NOT_RECORDED'
        CHECK (
            availability_status IN (
                'AVAILABLE',
                'BUSY',
                'ON_BREAK',
                'LATE',
                'UNAVAILABLE',
                'ON_CALL',
                'STATUS_NOT_RECORDED'
            )
        ),

    expected_available_at timestamptz,

    reason text,

    last_updated_by uuid
        REFERENCES auth.users(id) ON DELETE SET NULL,

    updated_at timestamptz NOT NULL DEFAULT now()
);


-- ------------------------------------------------------------
-- 3. AVAILABILITY CHANGE HISTORY
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.doctor_availability_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    doctor_user_id uuid NOT NULL
        REFERENCES auth.users(id) ON DELETE CASCADE,

    previous_status text
        CHECK (
            previous_status IS NULL
            OR previous_status IN (
                'AVAILABLE',
                'BUSY',
                'ON_BREAK',
                'LATE',
                'UNAVAILABLE',
                'ON_CALL',
                'STATUS_NOT_RECORDED'
            )
        ),

    new_status text NOT NULL
        CHECK (
            new_status IN (
                'AVAILABLE',
                'BUSY',
                'ON_BREAK',
                'LATE',
                'UNAVAILABLE',
                'ON_CALL',
                'STATUS_NOT_RECORDED'
            )
        ),

    expected_available_at timestamptz,

    reason text,

    changed_by uuid
        REFERENCES auth.users(id) ON DELETE SET NULL,

    created_at timestamptz NOT NULL DEFAULT now()
);


CREATE INDEX IF NOT EXISTS
    idx_doctor_availability_events_doctor_created
ON public.doctor_availability_events (
    doctor_user_id,
    created_at DESC
);


-- ------------------------------------------------------------
-- 4. CLINICALLY APPROVED SPECIALITY ROUTING
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.clinical_specialty_routes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    presentation_key text NOT NULL UNIQUE,

    department text NOT NULL,

    speciality text NOT NULL,

    approval_status text NOT NULL DEFAULT 'PENDING'
        CHECK (
            approval_status IN (
                'PENDING',
                'APPROVED',
                'REJECTED'
            )
        ),

    source_reference text,

    approved_by uuid
        REFERENCES auth.users(id) ON DELETE SET NULL,

    approved_at timestamptz,

    is_active boolean NOT NULL DEFAULT false,

    created_at timestamptz NOT NULL DEFAULT now(),

    updated_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT approved_route_requires_evidence
        CHECK (
            approval_status <> 'APPROVED'
            OR (
                approved_by IS NOT NULL
                AND approved_at IS NOT NULL
                AND source_reference IS NOT NULL
                AND length(trim(source_reference)) > 0
            )
        ),

    -- Pending and rejected mappings cannot be activated.
    CONSTRAINT active_route_requires_approval
        CHECK (
            is_active = false
            OR approval_status = 'APPROVED'
        ),

    CONSTRAINT valid_presentation_key
        CHECK (length(trim(presentation_key)) > 0),

    CONSTRAINT valid_department
        CHECK (length(trim(department)) > 0),

    CONSTRAINT valid_speciality
        CHECK (length(trim(speciality)) > 0)
);


CREATE INDEX IF NOT EXISTS
    idx_clinical_specialty_routes_active
ON public.clinical_specialty_routes (
    approval_status,
    is_active,
    speciality
);


-- ------------------------------------------------------------
-- 5. DOCTOR ASSIGNMENT REQUESTS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.doctor_assignments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    patient_id uuid NOT NULL
        REFERENCES public.patients(id) ON DELETE RESTRICT,

    visit_id uuid NOT NULL
        REFERENCES public.visits(id) ON DELETE RESTRICT,

    -- Kept as UUID until the correct triage assessment
    -- table and primary-key relationship are verified.
    assessment_id uuid,

    doctor_user_id uuid NOT NULL
        REFERENCES auth.users(id) ON DELETE RESTRICT,

    speciality text NOT NULL,

    department text NOT NULL,

    presentation_key text NOT NULL,

    routing_reason text NOT NULL,

    availability_status_at_assignment text NOT NULL
        CHECK (
            availability_status_at_assignment IN (
                'AVAILABLE',
                'BUSY',
                'ON_BREAK',
                'LATE',
                'UNAVAILABLE',
                'ON_CALL',
                'STATUS_NOT_RECORDED'
            )
        ),

    assignment_status text NOT NULL DEFAULT 'REQUESTED'
        CHECK (
            assignment_status IN (
                'REQUESTED',
                'ACCEPTED',
                'DECLINED',
                'CANCELLED',
                'COMPLETED'
            )
        ),

    assigned_by uuid NOT NULL
        REFERENCES auth.users(id) ON DELETE RESTRICT,

    doctor_response_at timestamptz,

    doctor_response_note text,

    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT valid_assignment_speciality
        CHECK (length(trim(speciality)) > 0),

    CONSTRAINT valid_assignment_department
        CHECK (length(trim(department)) > 0),

    CONSTRAINT valid_assignment_reason
        CHECK (length(trim(routing_reason)) > 0)
);


CREATE INDEX IF NOT EXISTS
    idx_doctor_assignments_doctor_status_created
ON public.doctor_assignments (
    doctor_user_id,
    assignment_status,
    created_at DESC
);


CREATE INDEX IF NOT EXISTS
    idx_doctor_assignments_visit_created
ON public.doctor_assignments (
    visit_id,
    created_at DESC
);


-- ------------------------------------------------------------
-- 6. ROW LEVEL SECURITY
-- ------------------------------------------------------------

ALTER TABLE public.doctor_schedules
ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.doctor_availability
ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.doctor_availability_events
ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.clinical_specialty_routes
ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.doctor_assignments
ENABLE ROW LEVEL SECURITY;


-- No direct browser access to these tables.
-- Access is through authenticated Flask backend routes.

REVOKE ALL ON TABLE public.doctor_schedules
FROM anon, authenticated;

REVOKE ALL ON TABLE public.doctor_availability
FROM anon, authenticated;

REVOKE ALL ON TABLE public.doctor_availability_events
FROM anon, authenticated;

REVOKE ALL ON TABLE public.clinical_specialty_routes
FROM anon, authenticated;

REVOKE ALL ON TABLE public.doctor_assignments
FROM anon, authenticated;


-- ------------------------------------------------------------
-- 7. BACKEND SERVICE ROLE PERMISSIONS
-- ------------------------------------------------------------

GRANT USAGE ON SCHEMA public TO service_role;


GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.doctor_schedules
TO service_role;


GRANT SELECT, INSERT, UPDATE
ON TABLE public.doctor_availability
TO service_role;


GRANT SELECT, INSERT
ON TABLE public.doctor_availability_events
TO service_role;


-- The backend needs to create pending routes and
-- update them only after clinical supervisor approval.

GRANT SELECT, INSERT, UPDATE
ON TABLE public.clinical_specialty_routes
TO service_role;


GRANT SELECT, INSERT, UPDATE
ON TABLE public.doctor_assignments
TO service_role;


GRANT SELECT
ON TABLE
    public.patients,
    public.visits,
    public.staff_profiles,
    public.user_roles
TO service_role;


-- ------------------------------------------------------------
-- 8. TABLE DOCUMENTATION
-- ------------------------------------------------------------

COMMENT ON TABLE public.doctor_schedules IS
    'Doctor weekly duty schedules. Times are interpreted using the stored IANA timezone.';

COMMENT ON TABLE public.doctor_availability IS
    'Current operational doctor status. Missing status is never treated as available.';

COMMENT ON TABLE public.doctor_availability_events IS
    'Append-only history of doctor availability changes.';

COMMENT ON TABLE public.clinical_specialty_routes IS
    'Presentation-to-speciality routing mappings. Only clinically approved active mappings may be used.';

COMMENT ON TABLE public.doctor_assignments IS
    'Nurse-created doctor assignment requests. Doctor acceptance is recorded separately.';

COMMENT ON COLUMN public.doctor_assignments.assessment_id IS
    'Assessment session UUID. Add a foreign key only after confirming the existing triage assessment table and primary key.';


-- ------------------------------------------------------------
-- END OF MIGRATION
-- ------------------------------------------------------------
