-- IntelliTriage Phase 1: clinician-approved speciality routing priorities.
-- Rank 1 is highest priority. No ranks are generated automatically.
-- This is additive and does not modify the existing clinical route catalogue.

CREATE TABLE IF NOT EXISTS public.clinical_specialty_route_priorities (
    presentation_key text PRIMARY KEY
        REFERENCES public.clinical_specialty_routes (presentation_key)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    priority_rank smallint NOT NULL
        CHECK (priority_rank BETWEEN 1 AND 20),
    priority_reason text NOT NULL
        CHECK (char_length(btrim(priority_reason)) BETWEEN 10 AND 1000),
    source_reference text NOT NULL
        CHECK (char_length(btrim(source_reference)) BETWEEN 1 AND 1000),
    approved_by uuid NOT NULL,
    approved_at timestamptz NOT NULL DEFAULT now(),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_clinical_specialty_route_priorities_active_rank
    ON public.clinical_specialty_route_priorities (is_active, priority_rank)
    WHERE is_active = true;

ALTER TABLE public.clinical_specialty_route_priorities ENABLE ROW LEVEL SECURITY;

-- Backend access uses the Supabase service-role client. Do not grant direct
-- table access to anon/authenticated client roles.
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE public.clinical_specialty_route_priorities
    TO service_role;

COMMENT ON TABLE public.clinical_specialty_route_priorities IS
    'Evidence-backed speciality routing priority reviewed by an approved doctor whose registered specialization matches the approved clinical route.';

COMMENT ON COLUMN public.clinical_specialty_route_priorities.priority_rank IS
    'Clinician-approved routing order: 1 is highest. It is not an ML score.';
