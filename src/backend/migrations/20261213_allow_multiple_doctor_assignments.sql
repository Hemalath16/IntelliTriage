-- Query name: PRIORITY_4_ALLOW_MULTIPLE_ACTIVE_ASSIGNMENTS_PER_DOCTOR
-- Purpose: Remove the database-level one-active-assignment-per-doctor restriction.
-- Existing assignment rows and statuses are preserved.
-- Availability and active duty schedule checks remain enforced by the API.
-- No arbitrary per-doctor capacity limit is introduced.

DROP INDEX IF EXISTS public.uq_doctor_assignments_one_active_per_doctor;
