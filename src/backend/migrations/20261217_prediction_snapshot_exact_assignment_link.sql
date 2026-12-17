-- IntelliTriage Phase 4: immutable prediction snapshots and exact assignment linkage.
-- Apply after the existing prediction and doctor-assignment migrations.
-- Existing records remain readable; only newly linked assignments require the exact prediction.

DO $$
BEGIN
    IF to_regclass('public.disease_prediction_demo_results') IS NULL THEN
        RAISE EXCEPTION 'Required table public.disease_prediction_demo_results does not exist.';
    END IF;
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION 'Required table public.doctor_assignments does not exist.';
    END IF;
    IF to_regclass('public.disease_prediction_feedback') IS NULL THEN
        RAISE EXCEPTION 'Required table public.disease_prediction_feedback does not exist.';
    END IF;
END
$$;

ALTER TABLE public.disease_prediction_demo_results
    ADD COLUMN IF NOT EXISTS input_snapshot jsonb,
    ADD COLUMN IF NOT EXISTS input_snapshot_version text;

ALTER TABLE public.doctor_assignments
    ADD COLUMN IF NOT EXISTS prediction_result_id uuid;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'doctor_assignments_prediction_result_id_fkey'
          AND conrelid = 'public.doctor_assignments'::regclass
    ) THEN
        ALTER TABLE public.doctor_assignments
            ADD CONSTRAINT doctor_assignments_prediction_result_id_fkey
            FOREIGN KEY (prediction_result_id)
            REFERENCES public.disease_prediction_demo_results(id)
            ON DELETE RESTRICT;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_doctor_assignments_prediction_result
    ON public.doctor_assignments (prediction_result_id)
    WHERE prediction_result_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_demo_prediction_snapshot_version
    ON public.disease_prediction_demo_results (input_snapshot_version);

-- Snapshot and model output are append-only. Other operational columns, if any,
-- may still be updated without changing the saved prediction evidence.
CREATE OR REPLACE FUNCTION public.prevent_demo_prediction_snapshot_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.input_snapshot IS DISTINCT FROM NEW.input_snapshot
       OR OLD.input_snapshot_version IS DISTINCT FROM NEW.input_snapshot_version
       OR OLD.input_features IS DISTINCT FROM NEW.input_features
       OR OLD.prediction_output IS DISTINCT FROM NEW.prediction_output
       OR OLD.model_version IS DISTINCT FROM NEW.model_version
       OR OLD.feature_schema_version IS DISTINCT FROM NEW.feature_schema_version
       OR OLD.score_type IS DISTINCT FROM NEW.score_type THEN
        RAISE EXCEPTION 'Prediction evidence is immutable; create a new prediction instead of editing the saved snapshot.';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_prevent_demo_prediction_snapshot_mutation
    ON public.disease_prediction_demo_results;

CREATE TRIGGER trg_prevent_demo_prediction_snapshot_mutation
BEFORE UPDATE ON public.disease_prediction_demo_results
FOR EACH ROW
EXECUTE FUNCTION public.prevent_demo_prediction_snapshot_mutation();

-- The linked prediction must belong to the same patient and visit as the assignment.
-- Once set, the link cannot be changed to another prediction.
CREATE OR REPLACE FUNCTION public.validate_doctor_assignment_prediction_link()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    prediction_patient_id uuid;
    prediction_visit_id uuid;
BEGIN
    IF NEW.prediction_result_id IS NULL THEN
        RETURN NEW;
    END IF;

    IF TG_OP = 'UPDATE'
       AND OLD.prediction_result_id IS NOT NULL
       AND OLD.prediction_result_id IS DISTINCT FROM NEW.prediction_result_id THEN
        RAISE EXCEPTION 'An assignment prediction link cannot be changed after it has been set.';
    END IF;

    SELECT patient_id, visit_id
      INTO prediction_patient_id, prediction_visit_id
      FROM public.disease_prediction_demo_results
     WHERE id = NEW.prediction_result_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'The referenced prediction does not exist.';
    END IF;

    IF prediction_patient_id IS DISTINCT FROM NEW.patient_id
       OR prediction_visit_id IS DISTINCT FROM NEW.visit_id THEN
        RAISE EXCEPTION 'The prediction must belong to the same patient and visit as the assignment.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_validate_doctor_assignment_prediction_link
    ON public.doctor_assignments;

CREATE TRIGGER trg_validate_doctor_assignment_prediction_link
BEFORE INSERT OR UPDATE ON public.doctor_assignments
FOR EACH ROW
EXECUTE FUNCTION public.validate_doctor_assignment_prediction_link();

-- Feedback can only refer to the exact prediction already linked to its assignment.
CREATE OR REPLACE FUNCTION public.validate_prediction_feedback_assignment_link()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    assignment_patient_id uuid;
    assignment_visit_id uuid;
    assignment_doctor_id uuid;
    assignment_prediction_id uuid;
    prediction_model_version text;
BEGIN
    SELECT patient_id, visit_id, doctor_user_id, prediction_result_id
      INTO assignment_patient_id, assignment_visit_id, assignment_doctor_id, assignment_prediction_id
      FROM public.doctor_assignments
     WHERE id = NEW.assignment_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'The assignment referenced by feedback does not exist.';
    END IF;

    IF assignment_prediction_id IS NULL
       OR assignment_prediction_id IS DISTINCT FROM NEW.prediction_result_id THEN
        RAISE EXCEPTION 'Feedback must reference the exact prediction linked to the assignment.';
    END IF;

    IF assignment_patient_id IS DISTINCT FROM NEW.patient_id
       OR assignment_visit_id IS DISTINCT FROM NEW.visit_id
       OR assignment_doctor_id IS DISTINCT FROM NEW.doctor_user_id THEN
        RAISE EXCEPTION 'Feedback patient, visit, and doctor must match the linked assignment.';
    END IF;

    SELECT model_version
      INTO prediction_model_version
      FROM public.disease_prediction_demo_results
     WHERE id = NEW.prediction_result_id;

    IF prediction_model_version IS DISTINCT FROM NEW.model_version THEN
        RAISE EXCEPTION 'Feedback model_version must match the linked prediction.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_validate_prediction_feedback_assignment_link
    ON public.disease_prediction_feedback;

CREATE TRIGGER trg_validate_prediction_feedback_assignment_link
BEFORE INSERT ON public.disease_prediction_feedback
FOR EACH ROW
EXECUTE FUNCTION public.validate_prediction_feedback_assignment_link();

COMMENT ON COLUMN public.disease_prediction_demo_results.input_snapshot IS
    'Immutable JSON snapshot of exact inputs and context captured when this research prediction was generated.';
COMMENT ON COLUMN public.disease_prediction_demo_results.input_snapshot_version IS
    'Version of the prediction input snapshot contract.';
COMMENT ON COLUMN public.doctor_assignments.prediction_result_id IS
    'Exact disease_prediction_demo_results row that triggered this doctor assignment.';

-- Do not backfill historical assignment links by choosing the latest prediction:
-- that could associate an assignment with the wrong prediction.
