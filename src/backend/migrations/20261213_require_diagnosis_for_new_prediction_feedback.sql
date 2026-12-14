-- IntelliTriage: require a clinician-confirmed diagnosis on every NEW
-- doctor prediction-feedback record. Existing feedback rows are preserved.
-- Query name: 20261213_REQUIRE_DIAGNOSIS_FOR_NEW_PREDICTION_FEEDBACK

DO $$
BEGIN
    IF to_regclass('public.disease_prediction_feedback') IS NULL THEN
        RAISE EXCEPTION
            'Required table public.disease_prediction_feedback does not exist. Apply the existing disease-prediction feedback migration first.';
    END IF;
END
$$;

CREATE OR REPLACE FUNCTION public.require_confirmed_diagnosis_for_prediction_feedback()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.confirmed_diagnosis IS NULL
       OR length(trim(NEW.confirmed_diagnosis)) = 0 THEN
        RAISE EXCEPTION
            'A clinician-confirmed diagnosis is required for prediction feedback.'
            USING ERRCODE = '23514';
    END IF;

    IF NEW.feedback_status IN ('PARTIALLY_CORRECT', 'INCORRECT')
       AND (NEW.feedback_notes IS NULL OR length(trim(NEW.feedback_notes)) = 0) THEN
        RAISE EXCEPTION
            'Correction comments are required for partially correct or incorrect prediction feedback.'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_require_confirmed_diagnosis_prediction_feedback
ON public.disease_prediction_feedback;

CREATE TRIGGER trg_require_confirmed_diagnosis_prediction_feedback
BEFORE INSERT ON public.disease_prediction_feedback
FOR EACH ROW
EXECUTE FUNCTION public.require_confirmed_diagnosis_for_prediction_feedback();

COMMENT ON FUNCTION public.require_confirmed_diagnosis_for_prediction_feedback() IS
    'Requires a confirmed diagnosis for each newly inserted doctor prediction feedback record; historical rows are not rewritten.';
