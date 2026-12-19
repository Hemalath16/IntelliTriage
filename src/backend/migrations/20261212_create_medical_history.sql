-- Medical history table used by the existing clinical-record APIs.
-- Safe for projects where this table already exists; required columns are verified.

DO $$
BEGIN
    IF to_regclass('public.patients') IS NULL THEN
        RAISE EXCEPTION 'Required table public.patients does not exist.';
    END IF;
    IF to_regclass('public.user_roles') IS NULL THEN
        RAISE EXCEPTION 'Required table public.user_roles does not exist.';
    END IF;
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.doctor_assignments does not exist. Apply the nurse-routing migration first.';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.medical_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id uuid NOT NULL REFERENCES public.patients(id) ON DELETE RESTRICT,
    condition_name text NOT NULL CHECK (length(btrim(condition_name)) > 0),
    description text,
    diagnosed_date date,
    status text,
    recorded_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now()
);

DO $$
DECLARE
    missing_columns text;
BEGIN
    SELECT string_agg(required.column_name, ', ')
      INTO missing_columns
      FROM (VALUES
          ('id'), ('patient_id'), ('condition_name'), ('description'),
          ('diagnosed_date'), ('status'), ('recorded_by'), ('created_at')
      ) AS required(column_name)
     WHERE NOT EXISTS (
         SELECT 1
           FROM information_schema.columns c
          WHERE c.table_schema = 'public'
            AND c.table_name = 'medical_history'
            AND c.column_name = required.column_name
     );

    IF missing_columns IS NOT NULL THEN
        RAISE EXCEPTION
            'Existing public.medical_history table is missing required columns: %',
            missing_columns;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_medical_history_patient_created
    ON public.medical_history(patient_id, created_at DESC);

ALTER TABLE public.medical_history ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.medical_history FROM anon;
GRANT SELECT, INSERT ON TABLE public.medical_history TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.medical_history TO service_role;

-- doctor_assignments is intentionally not directly readable by authenticated
-- clients, so perform the assignment check through a narrowly scoped helper.
CREATE OR REPLACE FUNCTION public.can_access_assigned_patient_history(
    p_patient_id uuid
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
          FROM public.user_roles ur
          JOIN public.doctor_assignments da
            ON da.doctor_user_id = ur.user_id
         WHERE ur.user_id = auth.uid()
           AND lower(ur.role) = 'doctor'
           AND da.patient_id = p_patient_id
           AND da.assignment_status IN ('ACCEPTED', 'COMPLETED')
    );
$$;

REVOKE ALL ON FUNCTION public.can_access_assigned_patient_history(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.can_access_assigned_patient_history(uuid) FROM anon;
GRANT EXECUTE ON FUNCTION public.can_access_assigned_patient_history(uuid) TO authenticated;

DROP POLICY IF EXISTS medical_history_staff_read ON public.medical_history;
CREATE POLICY medical_history_staff_read
ON public.medical_history
FOR SELECT TO authenticated
USING (
    EXISTS (
        SELECT 1
          FROM public.user_roles ur
         WHERE ur.user_id = auth.uid()
           AND ur.role = 'nurse'
    )
    OR public.can_access_assigned_patient_history(
        medical_history.patient_id
    )
);

DROP POLICY IF EXISTS medical_history_staff_insert ON public.medical_history;
CREATE POLICY medical_history_staff_insert
ON public.medical_history
FOR INSERT TO authenticated
WITH CHECK (
    recorded_by = auth.uid()
    AND (
        EXISTS (
            SELECT 1
              FROM public.user_roles ur
             WHERE ur.user_id = auth.uid()
               AND ur.role = 'nurse'
        )
        OR public.can_access_assigned_patient_history(
            medical_history.patient_id
        )
    )
);

COMMENT ON TABLE public.medical_history IS
    'Patient medical history recorded by authorized clinical staff.';
