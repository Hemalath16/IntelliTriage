-- IntelliTriage: protect active doctor assignments at the patient-visit level.
-- This deliberately allows one doctor to have active assignments for different
-- patients or visits. It only blocks duplicate active assignments for the same
-- doctor + patient + visit combination.

DO $$
DECLARE
    duplicate_groups BIGINT;
BEGIN
    SELECT COUNT(*)
      INTO duplicate_groups
      FROM (
          SELECT doctor_user_id, patient_id, visit_id
            FROM public.doctor_assignments
           WHERE assignment_status IN ('REQUESTED', 'ACCEPTED')
           GROUP BY doctor_user_id, patient_id, visit_id
          HAVING COUNT(*) > 1
      ) AS duplicates;

    IF duplicate_groups > 0 THEN
        RAISE EXCEPTION
            'Cannot create active-assignment unique index: % duplicate doctor/patient/visit groups already exist. Review the duplicate query in BACKEND_BATCH_2_README.md and resolve records before rerunning this migration.',
            duplicate_groups;
    END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_doctor_assignments_active_per_patient_visit
    ON public.doctor_assignments (doctor_user_id, patient_id, visit_id)
    WHERE assignment_status IN ('REQUESTED', 'ACCEPTED');

COMMENT ON INDEX public.uq_doctor_assignments_active_per_patient_visit IS
    'Prevents duplicate active assignments for the same doctor, patient and visit while allowing the doctor to serve multiple patients/visits.';
