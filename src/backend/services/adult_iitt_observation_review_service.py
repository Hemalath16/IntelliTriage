
"""
Adult IITT observation completeness and data-quality review.

Reports missing, UNKNOWN, NOT_ASSESSED and conflicting findings.

The caller must supply the required observation codes from the
approved clinical specification. This service does not invent them.
"""

from services.adult_iitt_observation_history_service import (
    VALID_STATUSES,
)


def review_observation_snapshot(
    snapshot,
    required_observation_codes,
):
    """Review one assessment snapshot without assigning urgency."""

    if not isinstance(snapshot, dict) or not snapshot.get("is_valid"):
        return {
            "is_valid": False,
            "error": "A valid observation snapshot is required.",
        }

    if not isinstance(required_observation_codes, list):
        return {
            "is_valid": False,
            "error": "Required observation codes must be a list.",
        }

    required = []

    for code in required_observation_codes:
        if not isinstance(code, str) or not code.strip():
            return {
                "is_valid": False,
                "error": "Required observation codes must be non-empty text.",
            }

        normalized = code.strip().lower()

        if normalized not in required:
            required.append(normalized)

    observations = snapshot.get("current_observations", [])
    conflicts = snapshot.get("conflicting_observations", [])

    if not isinstance(observations, list) or not isinstance(conflicts, list):
        return {
            "is_valid": False,
            "error": "Snapshot observation collections are invalid.",
        }

    current_by_code = {}

    for item in observations:
        if not isinstance(item, dict):
            return {
                "is_valid": False,
                "error": "Current observation entries must be objects.",
            }

        code = item.get("observation_code")
        status = item.get("status")

        if not isinstance(code, str) or not code.strip():
            return {
                "is_valid": False,
                "error": "Current observation requires a code.",
            }

        if status not in VALID_STATUSES:
            return {
                "is_valid": False,
                "error": f"Invalid status for observation {code}.",
            }

        current_by_code[code.strip().lower()] = item

    conflict_codes = set()

    for item in conflicts:
        if not isinstance(item, dict):
            return {
                "is_valid": False,
                "error": "Conflicting observation entries must be objects.",
            }

        code = item.get("observation_code")

        if not isinstance(code, str) or not code.strip():
            return {
                "is_valid": False,
                "error": "Conflicting observation requires a code.",
            }

        conflict_codes.add(code.strip().lower())

    missing = []
    unknown = []
    not_assessed = []

    for code in required:
        if code in conflict_codes:
            continue

        item = current_by_code.get(code)

        if item is None:
            missing.append(code)
            continue

        if item["status"] == "UNKNOWN":
            unknown.append(code)

        elif item["status"] == "NOT_ASSESSED":
            not_assessed.append(code)

    review_required = bool(
        missing or unknown or not_assessed or conflict_codes
    )

    return {
        "is_valid": True,
        "visit_id": snapshot.get("visit_id"),
        "assessment_id": snapshot.get("assessment_id"),
        "missing_observations": missing,
        "unknown_observations": unknown,
        "not_assessed_observations": not_assessed,
        "conflicting_observations": sorted(conflict_codes),
        "review_required": review_required,
        "data_quality_status": (
            "DATA_REVIEW_REQUIRED"
            if review_required
            else "NO_RECORDED_DATA_QUALITY_ISSUES"
        ),
        "classification_enabled": False,
        "urgency_level": None,
        "requires_clinician_review": True,
    }
