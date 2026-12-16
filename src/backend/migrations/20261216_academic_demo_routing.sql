-- IntelliTriage academic demonstration routing.
-- Query name: PART2_20261216_ACADEMIC_DEMO_ROUTING
-- This table is separate from clinically approved clinical_specialty_routes.
-- Entries here are demonstration configuration only and are never clinical approval.

DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL THEN
        RAISE EXCEPTION 'Required Supabase table auth.users does not exist';
    END IF;
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION 'Required table public.doctor_assignments does not exist';
    END IF;
    IF to_regclass('public.staff_profiles') IS NULL THEN
        RAISE EXCEPTION 'Required table public.staff_profiles does not exist';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.demo_specialty_routes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    presentation_key text NOT NULL,
    display_name text NOT NULL,
    department text NOT NULL,
    speciality text NOT NULL,
    created_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT demo_route_key_not_empty CHECK (length(btrim(presentation_key)) > 0),
    CONSTRAINT demo_route_display_name_not_empty CHECK (length(btrim(display_name)) > 0),
    CONSTRAINT demo_route_department_not_empty CHECK (length(btrim(department)) > 0),
    CONSTRAINT demo_route_speciality_not_empty CHECK (length(btrim(speciality)) > 0),
    CONSTRAINT demo_route_unique_candidate_speciality_department
        UNIQUE (presentation_key, speciality, department)
);

CREATE INDEX IF NOT EXISTS idx_demo_specialty_routes_active_key
    ON public.demo_specialty_routes (is_active, presentation_key);

ALTER TABLE public.demo_specialty_routes ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.demo_specialty_routes FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.demo_specialty_routes TO service_role;

COMMENT ON TABLE public.demo_specialty_routes IS
    'Academic demonstration-only candidate-to-speciality routing configuration. These rows are not clinically approved mappings and must not be used for real patient-care decisions.';
COMMENT ON COLUMN public.demo_specialty_routes.created_by IS
    'Approved test doctor who configured this demonstration mapping; not a clinical approver record.';
