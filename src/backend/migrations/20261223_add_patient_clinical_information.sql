-- Store reusable, patient-level clinical information. Existing patient rows
-- remain unchanged and all new values are nullable until recorded by staff.
ALTER TABLE public.patients
    ADD COLUMN IF NOT EXISTS blood_group text,
    ADD COLUMN IF NOT EXISTS height_cm numeric(8, 2),
    ADD COLUMN IF NOT EXISTS weight_kg numeric(8, 2);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.patients'::regclass
          AND conname = 'patients_blood_group_valid'
    ) THEN
        ALTER TABLE public.patients
            ADD CONSTRAINT patients_blood_group_valid
            CHECK (
                blood_group IS NULL
                OR blood_group IN (
                    'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'Unknown'
                )
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.patients'::regclass
          AND conname = 'patients_height_cm_positive'
    ) THEN
        ALTER TABLE public.patients
            ADD CONSTRAINT patients_height_cm_positive
            CHECK (height_cm IS NULL OR height_cm > 0);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.patients'::regclass
          AND conname = 'patients_weight_kg_positive'
    ) THEN
        ALTER TABLE public.patients
            ADD CONSTRAINT patients_weight_kg_positive
            CHECK (weight_kg IS NULL OR weight_kg > 0);
    END IF;
END;
$$;

COMMENT ON COLUMN public.patients.blood_group IS
    'Patient-reported or documented blood group; Unknown is distinct from not recorded.';
COMMENT ON COLUMN public.patients.height_cm IS
    'Patient height in centimetres, when recorded.';
COMMENT ON COLUMN public.patients.weight_kg IS
    'Patient weight in kilograms, when recorded.';
