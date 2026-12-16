-- IntelliTriage: ML-supported disease candidate catalogue
-- Model: intellitriage-symbipredict-sparse-symptoms-v1
-- Dataset: SymbiPredict | Target column: Prognosis | Classes: 41
--
-- IMPORTANT:
-- 1. This catalogue records what the current ML model can output.
-- 2. It does NOT approve or create clinical speciality routes.
-- 3. speciality and department remain NULL until reviewed.
-- 4. Runtime clinical routing must continue to use ONLY active APPROVED
--    rows in public.clinical_specialty_routes.
-- 5. Academic demo routing remains separate in public.demo_specialty_routes.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.clinical_specialty_routes') IS NULL THEN
        RAISE EXCEPTION 'Required table public.clinical_specialty_routes does not exist. Stop and verify the project migrations.';
    END IF;
    IF to_regclass('auth.users') IS NULL THEN
        RAISE EXCEPTION 'Required Supabase table auth.users does not exist.';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.ml_disease_candidate_catalogue (
    presentation_key text PRIMARY KEY,
    display_name text NOT NULL,
    source_label text NOT NULL,
    dataset_name text NOT NULL DEFAULT 'SymbiPredict',
    target_column text NOT NULL DEFAULT 'Prognosis',
    model_version text NOT NULL,
    speciality text NULL,
    department text NULL,
    review_status text NOT NULL DEFAULT 'REQUIRES_CLINICAL_REVIEW',
    clinical_source_reference text NULL,
    reviewed_by uuid NULL REFERENCES auth.users(id) ON DELETE SET NULL,
    reviewed_at timestamptz NULL,
    is_supported_by_model boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ml_disease_catalogue_key_not_empty
        CHECK (length(btrim(presentation_key)) > 0),
    CONSTRAINT ml_disease_catalogue_display_not_empty
        CHECK (length(btrim(display_name)) > 0),
    CONSTRAINT ml_disease_catalogue_speciality_department_pair
        CHECK ((speciality IS NULL AND department IS NULL)
            OR (NULLIF(btrim(speciality), '') IS NOT NULL
                AND NULLIF(btrim(department), '') IS NOT NULL)),
    CONSTRAINT ml_disease_catalogue_review_status_check
        CHECK (review_status IN (
            'REQUIRES_CLINICAL_REVIEW',
            'IN_REVIEW',
            'REVIEWED_PENDING_ROUTING_APPROVAL'
        ))
);

CREATE INDEX IF NOT EXISTS idx_ml_disease_catalogue_review_status
    ON public.ml_disease_candidate_catalogue (review_status, is_supported_by_model);

ALTER TABLE public.ml_disease_candidate_catalogue ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.ml_disease_candidate_catalogue FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.ml_disease_candidate_catalogue TO service_role;

COMMENT ON TABLE public.ml_disease_candidate_catalogue IS
    'Catalogue of disease labels supported by IntelliTriage ML model versions. This table is not a clinical routing approval table.';
COMMENT ON COLUMN public.ml_disease_candidate_catalogue.speciality IS
    'Nullable until clinical review. This value alone never authorizes routing.';
COMMENT ON COLUMN public.ml_disease_candidate_catalogue.review_status IS
    'Catalogue review tracking only. Clinical routing approval remains exclusively in clinical_specialty_routes.';

INSERT INTO public.ml_disease_candidate_catalogue
    (presentation_key, display_name, source_label, dataset_name, target_column, model_version,
     speciality, department, review_status, is_supported_by_model)
VALUES
    ('acne', 'Acne', 'Acne', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('aids', 'AIDS', 'AIDS', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('alcoholic_hepatitis', 'Alcoholic Hepatitis', 'Alcoholic Hepatitis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('allergy', 'Allergy', 'Allergy', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('arthritis', 'Arthritis', 'Arthritis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('bronchial_asthma', 'Bronchial Asthma', 'Bronchial Asthma', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('cervical_spondylosis', 'Cervical Spondylosis', 'Cervical Spondylosis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('chickenpox', 'Chickenpox', 'Chickenpox', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('chronic_cholestasis', 'Chronic Cholestasis', 'Chronic Cholestasis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('common_cold', 'Common Cold', 'Common Cold', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('dengue', 'Dengue', 'Dengue', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('diabetes', 'Diabetes', 'Diabetes', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('dimorphic_hemmorhoids_piles', 'Dimorphic Hemmorhoids (piles)', 'Dimorphic Hemmorhoids (piles)', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('drug_reaction', 'Drug Reaction', 'Drug Reaction', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('fungal_infection', 'Fungal Infection', 'Fungal Infection', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('gastroenteritis', 'Gastroenteritis', 'Gastroenteritis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('gerd', 'GERD', 'GERD', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('heart_attack', 'Heart Attack', 'Heart Attack', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hepatitis_a', 'Hepatitis A', 'Hepatitis A', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hepatitis_b', 'Hepatitis B', 'Hepatitis B', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hepatitis_c', 'Hepatitis C', 'Hepatitis C', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hepatitis_d', 'Hepatitis D', 'Hepatitis D', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hepatitis_e', 'Hepatitis E', 'Hepatitis E', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hypertension', 'Hypertension', 'Hypertension', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hyperthyroidism', 'Hyperthyroidism', 'Hyperthyroidism', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hypoglycemia', 'Hypoglycemia', 'Hypoglycemia', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('hypothyroidism', 'Hypothyroidism', 'Hypothyroidism', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('impetigo', 'Impetigo', 'Impetigo', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('jaundice', 'Jaundice', 'Jaundice', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('malaria', 'Malaria', 'Malaria', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('migraine', 'Migraine', 'Migraine', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('osteoarthritis', 'Osteoarthritis', 'Osteoarthritis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('paralysis_brain_hemorrhage', 'Paralysis (brain hemorrhage)', 'Paralysis (brain hemorrhage)', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('peptic_ulcer_disease', 'Peptic Ulcer Disease', 'Peptic Ulcer Disease', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('pneumonia', 'Pneumonia', 'Pneumonia', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('psoriasis', 'Psoriasis', 'Psoriasis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('tuberculosis', 'Tuberculosis', 'Tuberculosis', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('typhoid', 'Typhoid', 'Typhoid', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('urinary_tract_infection', 'Urinary Tract Infection', 'Urinary Tract Infection', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('varicose_veins', 'Varicose Veins', 'Varicose Veins', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE),
    ('vertigo', 'Vertigo', 'Vertigo', 'SymbiPredict', 'Prognosis', 'intellitriage-symbipredict-sparse-symptoms-v1', NULL, NULL, 'REQUIRES_CLINICAL_REVIEW', TRUE)
ON CONFLICT (presentation_key) DO UPDATE
SET display_name = EXCLUDED.display_name,
    source_label = EXCLUDED.source_label,
    dataset_name = EXCLUDED.dataset_name,
    target_column = EXCLUDED.target_column,
    model_version = EXCLUDED.model_version,
    is_supported_by_model = EXCLUDED.is_supported_by_model,
    updated_at = now();

-- Compare the 41 model-supported candidates with existing active clinical approvals.
-- This is read-only. It does not approve, insert, or modify clinical routes.
SELECT
    c.presentation_key,
    c.display_name,
    c.speciality AS catalogue_speciality,
    c.department AS catalogue_department,
    c.review_status AS catalogue_review_status,
    COUNT(r.presentation_key) FILTER (
        WHERE r.approval_status = 'APPROVED' AND r.is_active IS TRUE
    ) AS active_approved_route_count,
    STRING_AGG(
        DISTINCT CONCAT_WS(' / ', r.speciality, r.department),
        '; '
        ORDER BY CONCAT_WS(' / ', r.speciality, r.department)
    ) FILTER (
        WHERE r.approval_status = 'APPROVED' AND r.is_active IS TRUE
    ) AS existing_approved_routes,
    CASE
        WHEN COUNT(r.presentation_key) FILTER (
            WHERE r.approval_status = 'APPROVED' AND r.is_active IS TRUE
        ) > 0 THEN 'APPROVED_MAPPING_EXISTS_CHECK_DETAILS'
        ELSE 'REQUIRES_CLINICAL_REVIEW'
    END AS effective_routing_status
FROM public.ml_disease_candidate_catalogue c
LEFT JOIN public.clinical_specialty_routes r
    ON r.presentation_key = c.presentation_key
GROUP BY
    c.presentation_key, c.display_name, c.speciality, c.department, c.review_status
ORDER BY c.display_name;

COMMIT;
