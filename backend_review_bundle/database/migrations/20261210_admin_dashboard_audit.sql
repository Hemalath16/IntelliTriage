
-- IntelliTriage Admin Dashboard Audit Migration
-- Safe to execute more than once.

CREATE TABLE IF NOT EXISTS public.admin_audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    actor_user_id uuid
        REFERENCES auth.users(id)
        ON DELETE SET NULL,

    action text NOT NULL,
    target_type text NOT NULL,
    target_user_id uuid,

    summary text NOT NULL,

    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,

    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_admin_audit_logs_created_at
ON public.admin_audit_logs (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_admin_audit_logs_actor_user_id
ON public.admin_audit_logs (actor_user_id);

CREATE INDEX IF NOT EXISTS idx_admin_audit_logs_action
ON public.admin_audit_logs (action);

ALTER TABLE public.admin_audit_logs
ENABLE ROW LEVEL SECURITY;

-- Keep the audit table inaccessible to browser roles.
REVOKE ALL ON TABLE public.admin_audit_logs
FROM anon, authenticated;

-- The Flask backend uses the service-role client.
GRANT USAGE ON SCHEMA public TO service_role;

GRANT SELECT, INSERT ON TABLE public.admin_audit_logs
TO service_role;
