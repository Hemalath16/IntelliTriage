-- IntelliTriage Nurse Workflow, Doctor Availability and Routing Migration
-- Apply once in Supabase SQL Editor after reviewing your existing schema.
-- No clinical speciality mappings are seeded by this migration.
-- A qualified clinical supervisor must approve each mapping before it is active.

CREATE TABLE IF NOT EXISTS public.doctor_schedules (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    day_of_week smallint NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    start_time time NOT NULL,
    end_time time NOT NULL,
    timezone text NOT NULL DEFAULT 'Asia/Kolkata',
    is_active boolean NOT NULL DEFAULT true,
    created_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT doctor_schedule_time_range CHECK (start_time <> end_time)
);

CREATE INDEX IF NOT EXISTS idx_doctor_schedules_doctor_day_active
    ON public.doctor_schedules (doctor_user_id, day_of_week, is_active);

CREATE TABLE IF NOT EXISTS public.doctor_availability (
    doctor_user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    availability_status text NOT NULL DEFAULT 'STATUS_NOT_RECORDED'
        CHECK (availability_status IN (
            'AVAILABLE', 'BUSY', 'ON_BREAK', 'LATE',
            'UNAVAILABLE', 'ON_CALL', 'STATUS_NOT_RECORDED'
        )),
    expected_available_at timestamptz,
    reason text,
    last_updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.doctor_availability_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    previous_status text,
    new_status text NOT NULL,
    expected_available_at timestamptz,
    reason text,
    changed_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_doctor_availability_events_doctor_created
    ON public.doctor_availability_events (doctor_user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.clinical_specialty_routes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    presentation_key text NOT NULL UNIQUE,
    department text NOT NULL,
    speciality text NOT NULL,
    approval_status text NOT NULL DEFAULT 'PENDING'
        CHECK (approval_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    source_reference text,
    approved_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    approved_at timestamptz,
    is_active boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT approved_route_requires_evidence CHECK (
        approval_status <> 'APPROVED'
        OR (approved_by IS NOT NULL AND approved_at IS NOT NULL
            AND source_reference IS NOT NULL AND length(trim(source_reference)) > 0)
    )
);

CREATE INDEX IF NOT EXISTS idx_clinical_specialty_routes_active
    ON public.clinical_specialty_routes (approval_status, is_active, speciality);

CREATE TABLE IF NOT EXISTS public.doctor_assignments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id uuid NOT NULL REFERENCES public.patients(id) ON DELETE RESTRICT,
    visit_id uuid NOT NULL REFERENCES public.visits(id) ON DELETE RESTRICT,
    assessment_id uuid,
    doctor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    speciality text NOT NULL,
    department text NOT NULL,
    presentation_key text NOT NULL,
    routing_reason text NOT NULL,
    availability_status_at_assignment text NOT NULL,
    assignment_status text NOT NULL DEFAULT 'REQUESTED'
        CHECK (assignment_status IN (
            'REQUESTED', 'ACCEPTED', 'DECLINED', 'CANCELLED', 'COMPLETED'
        )),
    assigned_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    doctor_response_at timestamptz,
    doctor_response_note text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_doctor_assignments_doctor_status_created
    ON public.doctor_assignments (doctor_user_id, assignment_status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_doctor_assignments_visit_created
    ON public.doctor_assignments (visit_id, created_at DESC);

-- These tables are accessed through the authenticated Flask backend's
-- service-role client, after application-level role verification.
ALTER TABLE public.doctor_schedules ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctor_availability ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctor_availability_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.clinical_specialty_routes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctor_assignments ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.doctor_schedules FROM anon, authenticated;
REVOKE ALL ON TABLE public.doctor_availability FROM anon, authenticated;
REVOKE ALL ON TABLE public.doctor_availability_events FROM anon, authenticated;
REVOKE ALL ON TABLE public.clinical_specialty_routes FROM anon, authenticated;
REVOKE ALL ON TABLE public.doctor_assignments FROM anon, authenticated;

GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.doctor_schedules TO service_role;
GRANT SELECT, INSERT, UPDATE ON public.doctor_availability TO service_role;
GRANT SELECT, INSERT ON public.doctor_availability_events TO service_role;
GRANT SELECT ON public.clinical_specialty_routes TO service_role;
GRANT SELECT, INSERT, UPDATE ON public.doctor_assignments TO service_role;
GRANT SELECT ON public.patients, public.visits, public.staff_profiles, public.user_roles TO service_role;

COMMENT ON TABLE public.doctor_availability IS
    'Operational availability entered by the doctor; missing status is not treated as available.';
COMMENT ON TABLE public.clinical_specialty_routes IS
    'Presentation-to-speciality routing rules. Only clinically approved active mappings may be used.';
COMMENT ON TABLE public.doctor_assignments IS
    'Nurse-created doctor assignment requests; doctor confirmation is recorded separately.';
