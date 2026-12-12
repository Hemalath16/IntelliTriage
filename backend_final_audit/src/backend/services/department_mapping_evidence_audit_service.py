
"""
Department and speciality mapping evidence audit.

Checks registry completeness and recorded approval evidence.
Does not authenticate reviewers or create clinical mappings.
"""

from datetime import datetime


VALID_APPROVAL_STATUSES = {
    "PENDING",
    "APPROVED",
    "REJECTED",
}

REQUIRED_FIELDS = [
    "clinical_presentation",
    "department",
    "speciality",
    "protocol_version",
    "source_reference",
    "approval_status",
]


def _valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )

    except (ValueError, OverflowError):
        return False


def audit_department_registry_evidence(registry_entries):
    """Audit department mapping structure and approval evidence."""

    if not isinstance(registry_entries, list):
        return {
            "is_valid": False,
            "error": "Registry entries must be a list.",
            "entries": [],
        }

    normalized = []
    errors = []
    presentation_indexes = {}

    for index, entry in enumerate(registry_entries):
        if not isinstance(entry, dict):
            errors.append({
                "index": index,
                "reason": "Registry entry must be an object.",
            })
            continue

        missing = []

        for field in REQUIRED_FIELDS:
            value = entry.get(field)

            if not isinstance(value, str) or not value.strip():
                missing.append(field)

        status = entry.get("approval_status")

        if isinstance(status, str):
            status = status.strip().upper()

            if status not in VALID_APPROVAL_STATUSES:
                missing.append("valid_approval_status")
        else:
            status = None
            missing.append("valid_approval_status")

        presentation = entry.get("clinical_presentation")

        if isinstance(presentation, str) and presentation.strip():
            key = " ".join(presentation.strip().lower().split())
            presentation_indexes.setdefault(key, []).append(index)
        else:
            key = None

        if status == "APPROVED":
            for field in (
                "clinical_reviewer",
                "clinical_reviewer_role",
            ):
                value = entry.get(field)

                if not isinstance(value, str) or not value.strip():
                    missing.append(field)

            if not _valid_timestamp(entry.get("approval_date")):
                missing.append("approval_date_timezone_aware")

        normalized.append({
            "index": index,
            "clinical_presentation": presentation,
            "approval_status": status,
            "missing_fields": sorted(set(missing)),
            "evidence_complete": len(missing) == 0,
            "approval_evidence_status": (
                "RECORDED_NOT_AUTHENTICATED"
                if status == "APPROVED" and not missing
                else "INCOMPLETE_OR_NOT_APPROVED"
            ),
        })

    duplicate_presentations = {
        key: indexes
        for key, indexes in presentation_indexes.items()
        if len(indexes) > 1
    }

    for key, indexes in duplicate_presentations.items():
        errors.append({
            "presentation": key,
            "indexes": indexes,
            "reason": "Duplicate clinical presentation mapping.",
        })

        for item in normalized:
            if item["index"] in indexes:
                item["evidence_complete"] = False
                item["missing_fields"].append(
                    "duplicate_clinical_presentation"
                )
                item["approval_evidence_status"] = (
                    "DUPLICATE_MAPPING_REQUIRES_REVIEW"
                )

    eligible_count = sum(
        1
        for item in normalized
        if (
            item["approval_status"] == "APPROVED"
            and item["evidence_complete"]
        )
    )

    pending_count = sum(
        1 for item in normalized
        if item["approval_status"] == "PENDING"
    )

    rejected_count = sum(
        1 for item in normalized
        if item["approval_status"] == "REJECTED"
    )

    incomplete_count = sum(
        1 for item in normalized
        if not item["evidence_complete"]
    )

    return {
        "is_valid": True,
        "entries": normalized,
        "errors": errors,
        "registry_summary": {
            "total_entries": len(normalized),
            "eligible_approved_evidence_count": eligible_count,
            "pending_count": pending_count,
            "rejected_count": rejected_count,
            "incomplete_count": incomplete_count,
            "duplicate_presentation_count": len(
                duplicate_presentations
            ),
        },
        "approval_evidence_status": "RECORDED_NOT_AUTHENTICATED",
        "reviewer_authentication_performed": False,
        "clinical_mapping_created": False,
    }
