-- Academic-only doctor capabilities and manually entered demo labels.
-- These tables are isolated from model classes and clinically approved routes.
DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL OR to_regclass('public.staff_profiles') IS NULL THEN
        RAISE EXCEPTION 'Required auth.users and staff_profiles tables must exist';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.demo_doctor_additional_cases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    case_label text NOT NULL,
    normalized_case_key text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT demo_doctor_case_label_not_empty CHECK (length(btrim(case_label)) > 0),
    CONSTRAINT demo_doctor_case_key_not_empty CHECK (length(btrim(normalized_case_key)) > 0),
    CONSTRAINT demo_doctor_additional_case_unique UNIQUE (doctor_user_id, normalized_case_key)
);
CREATE INDEX IF NOT EXISTS idx_demo_doctor_additional_cases_doctor
    ON public.demo_doctor_additional_cases (doctor_user_id);
ALTER TABLE public.demo_doctor_additional_cases ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.demo_doctor_additional_cases FROM anon, authenticated;
GRANT SELECT, INSERT, DELETE ON TABLE public.demo_doctor_additional_cases TO service_role;
COMMENT ON TABLE public.demo_doctor_additional_cases IS
    'Unverified academic demonstration case labels associated with a doctor account; not a statement of clinical competency.';

CREATE TABLE IF NOT EXISTS public.custom_demo_disease_labels (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    label text NOT NULL,
    normalized_label text NOT NULL UNIQUE,
    created_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT custom_demo_disease_label_not_empty CHECK (length(btrim(label)) > 0),
    CONSTRAINT custom_demo_disease_key_not_empty CHECK (length(btrim(normalized_label)) > 0)
);
ALTER TABLE public.custom_demo_disease_labels ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.custom_demo_disease_labels FROM anon, authenticated;
GRANT SELECT, INSERT, DELETE ON TABLE public.custom_demo_disease_labels TO service_role;
COMMENT ON TABLE public.custom_demo_disease_labels IS
    'Manual academic demo labels only; never add these labels to ML prediction classes or clinical routing.';
