"""Turn PostgREST/PostgreSQL failures into safe, actionable API errors."""


def describe_database_error(
    error,
    *,
    resource,
    operation="load",
    migration=None,
    schema_prerequisite=None,
):
    """Return ``(message, status, code)`` without exposing row data or SQL."""
    code = str(getattr(error, "code", "") or "").strip()
    details = " ".join(
        str(getattr(error, attribute, "") or "")
        for attribute in ("message", "details", "hint")
    )
    error_text = f"{error} {details}".lower()

    if code == "42501" or any(
        marker in error_text
        for marker in ("permission denied", "row-level security", "violates row-level security")
    ):
        return (
            f"Database access was denied while trying to {operation} {resource}. Check the authenticated table grant and row-level security policy.",
            403,
            "DATABASE_PERMISSION_DENIED",
        )

    relation_missing = code == "42P01" or any(
        marker in error_text
        for marker in ("pgrst205", "could not find the table", "relation does not exist")
    )
    column_missing = code == "42703" or any(
        marker in error_text
        for marker in ("pgrst204", "could not find the column", "column does not exist")
    )
    schema_cache_stale = "schema cache" in error_text

    if relation_missing or column_missing or schema_cache_stale:
        action = (
            f"Apply {migration} and refresh the Supabase API schema."
            if migration
            else "Confirm the required public table and columns exist, then refresh the Supabase API schema."
        )
        if schema_prerequisite:
            action = f"{schema_prerequisite} {action}"
        return (
            f"The {resource} database schema is missing or out of date. {action}",
            503,
            "DATABASE_SCHEMA_MISSING",
        )

    safe_code = code if code and code.isalnum() else "unknown"
    return (
        f"Unable to {operation} {resource} because the database returned an error (code {safe_code}). Check the Flask backend logs.",
        500,
        "DATABASE_ERROR",
    )
