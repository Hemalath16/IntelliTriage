"""Fail-closed access to explicitly reviewed clinical triage rulesets."""

from config.supabase_client import get_admin_client


def valid_approval(record):
    return bool(
        isinstance(record, dict)
        and str(record.get("status", "")).upper() == "APPROVED"
        and record.get("approval_reference")
        and record.get("approved_by")
        and record.get("approved_at")
        and record.get("protocol_name")
        and record.get("protocol_version")
        and record.get("protocol_source")
    )


def load_active_approved_ruleset(client=None):
    """Return the single verified active release, or None; never fall back to it."""
    client = client or get_admin_client()
    rows = (client.table("clinical_triage_rulesets")
        .select("ruleset_id, protocol_name, protocol_version, status, approval_reference, approved_by, approved_at, is_active, protocol_source, ruleset_payload")
        .eq("status", "APPROVED").eq("is_active", True).limit(2).execute().data or [])
    if len(rows) != 1 or not valid_approval(rows[0]):
        return None
    row = rows[0]
    # Payload interpretation is intentionally unavailable until a reviewed,
    # versioned clinical payload contract is defined.
    if not valid_ruleset_payload(row.get("ruleset_payload")):
        return None
    return row


def valid_ruleset_payload(payload):
    """Validate adapter envelope only; never parses clinical criteria.

    Required envelope: contract_id, adapter_id, criteria_reference and
    criteria_document_hash. Criteria interpretation requires a separately
    reviewed adapter implementation; the current adapter intentionally rejects it.
    """
    if not isinstance(payload, dict):
        return False
    expected = {
        "contract_id": "intellitriage.triage-ruleset/v1",
        "adapter_id": "adult_iitt_v1",
    }
    return all(payload.get(key) == value for key, value in expected.items()) and all(
        isinstance(payload.get(key), str) and payload[key].strip()
        for key in ("criteria_reference", "criteria_document_hash")
    )


def evaluate_with_approved_ruleset(ruleset, patient, symptoms, vital_signs, observations):
    """Adapter boundary. No approved clinical criteria interpreter is shipped."""
    if not ruleset or not valid_approval(ruleset):
        return {"evaluation_status": "no_active_approved_ruleset", "classification_status": "PENDING_CLINICAL_APPROVAL", "urgency_level": None}
    if not valid_ruleset_payload(ruleset.get("ruleset_payload")):
        return {"evaluation_status": "unsupported_ruleset_payload", "classification_status": "PENDING_CLINICAL_APPROVAL", "urgency_level": None}
    return {
        "evaluation_status": "approved_adapter_unavailable",
        "classification_status": "PENDING_CLINICAL_APPROVAL",
        "urgency_level": None,
        "ruleset_id": ruleset["ruleset_id"],
        "protocol_name": ruleset["protocol_name"],
        "protocol_version": ruleset["protocol_version"],
        "approval_reference": ruleset["approval_reference"],
        "requires_clinician_review": True,
    }
