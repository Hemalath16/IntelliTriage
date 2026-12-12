
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'active_route_requires_approval'
          AND conrelid = 'public.clinical_specialty_routes'::regclass
    ) THEN
        ALTER TABLE public.clinical_specialty_routes
        ADD CONSTRAINT active_route_requires_approval
        CHECK (
            is_active = false
            OR approval_status = 'APPROVED'
        );
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'doctor_availability_events_new_status_check'
          AND conrelid = 'public.doctor_availability_events'::regclass
    ) THEN
        ALTER TABLE public.doctor_availability_events
        ADD CONSTRAINT doctor_availability_events_new_status_check
        CHECK (
            new_status IN (
                'AVAILABLE', 'BUSY', 'ON_BREAK', 'LATE',
                'UNAVAILABLE', 'ON_CALL', 'STATUS_NOT_RECORDED'
            )
        );
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'doctor_assignments_availability_status_check'
          AND conrelid = 'public.doctor_assignments'::regclass
    ) THEN
        ALTER TABLE public.doctor_assignments
        ADD CONSTRAINT doctor_assignments_availability_status_check
        CHECK (
            availability_status_at_assignment IN (
                'AVAILABLE', 'BUSY', 'ON_BREAK', 'LATE',
                'UNAVAILABLE', 'ON_CALL', 'STATUS_NOT_RECORDED'
            )
        );
    END IF;
END
$$;

GRANT SELECT, INSERT, UPDATE
ON TABLE public.clinical_specialty_routes
TO service_role;
