"""Validation helpers for assessment-session scoped visit data."""


def find_assessment_session(client, session_id, visit_id, patient_id=None):
    """Return the session only when its visit and optional patient match."""
    query = (
        client.table("assessment_sessions")
        .select("id, patient_id, visit_id, session_status")
        .eq("id", session_id)
        .eq("visit_id", visit_id)
    )
    if patient_id is not None:
        query = query.eq("patient_id", patient_id)
    rows = query.limit(1).execute().data or []
    return rows[0] if rows else None
