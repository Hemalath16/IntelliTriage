"""Fail-closed presentation rules for persisted clinical triage records.

Legacy triage rows predate stored protocol and reviewer approval metadata.
They remain in the database for audit, but must not be exposed as final
urgency classifications until an approved release and per-result evidence
are both present.
"""


# Classification remains disabled until the project records and verifies the
# required clinical approval and validation evidence.
CLASSIFICATION_ENABLED = False

PENDING_CLASSIFICATION_STATUS = "PENDING_CLINICAL_APPROVAL"


def is_approved_final_classification(record):
    if not CLASSIFICATION_ENABLED or not isinstance(record, dict):
        return False

    return bool(
        str(record.get("classification_status") or "").upper() == "APPROVED"
        and str(record.get("protocol_name") or "").strip()
        and str(record.get("protocol_version") or "").strip()
        and str(record.get("approval_reference") or "").strip()
        and record.get("approved_by")
        and record.get("approved_at")
        and record.get("urgency_level")
    )


def prepare_triage_result_for_display(record):
    """Return safe result metadata without altering the stored audit row."""
    if not isinstance(record, dict):
        return None

    result = dict(record)
    if is_approved_final_classification(record):
        result["classification_status"] = "APPROVED"
        result["requires_clinician_review"] = False
        return result

    result["classification_status"] = PENDING_CLASSIFICATION_STATUS
    result["urgency_level"] = None
    result["possible_conditions"] = []
    result["red_flags"] = []
    result["requires_clinician_review"] = True
    result["classification_notice"] = (
        "This saved record has no verified clinical approval metadata. "
        "Its historical urgency and rule outputs are withheld from final display."
    )
    result["explanation"] = {
        "summary": "Final triage classification is pending clinical approval.",
        "clinical_rule_explanation": (
            "The stored result cannot be presented as approved without an "
            "approved protocol version and reviewer evidence."
        ),
    }
    return result
