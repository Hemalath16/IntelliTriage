"""
IntelliTriage Department and Speciality Mapping Registry.

DRAFT DEVELOPMENT SERVICE.

Purpose:
- Validate clinical presentation mappings.
- Record department and speciality recommendations.
- Retain source and protocol version information.
- Retain supervisor approval evidence.
- Expose only mappings marked APPROVED with complete evidence.

No default clinical mappings are created.

This service does not diagnose patients or determine urgency.
The approval fields are recorded evidence and do not independently
authenticate the clinical reviewer.
"""

from datetime import datetime


VALID_APPROVAL_STATUSES = {
    "PENDING",
    "APPROVED",
    "REJECTED",
}


REQUIRED_MAPPING_FIELDS = (
    "clinical_presentation",
    "department",
    "speciality",
    "protocol_version",
    "source_reference",
    "approval_status",
)


APPROVAL_EVIDENCE_FIELDS = (
    "clinical_reviewer",
    "clinical_reviewer_role",
    "approval_date",
)


def normalize_presentation(value):
    """Normalize a clinical presentation for registry lookup."""

    if not isinstance(value, str):
        return None

    normalized = " ".join(value.strip().casefold().split())

    return normalized or None


def _valid_timezone_aware_timestamp(value):
    """Require a timezone-aware ISO 8601 approval timestamp."""

    if not isinstance(value, str) or not value.strip():
        return False

    timestamp = value.strip()

    if "T" not in timestamp.upper():
        return False

    try:
        parsed = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )

    except (ValueError, OverflowError):
        return False


def validate_department_registry(entries):
    """
    Validate a list of department mapping records.

    APPROVED entries require:
    - clinical reviewer
    - reviewer role/designation
    - timezone-aware approval timestamp
    - source reference
    - protocol version

    PENDING and REJECTED records are never exposed as approved mappings.
    """

    errors = []
    normalized_entries = []
    seen_presentations = set()
    duplicate_presentations = set()

    if not isinstance(entries, list):
        return {
            "is_valid": False,
            "errors": [
                "Department mapping registry must be a list."
            ],
            "duplicate_presentations": [],
            "normalized_entries": [],
        }

    for index, entry in enumerate(entries):

        prefix = f"Mapping at position {index}"

        if not isinstance(entry, dict):
            errors.append(
                f"{prefix} must be an object."
            )
            continue

        missing_fields = [
            field
            for field in REQUIRED_MAPPING_FIELDS
            if field not in entry
        ]

        if missing_fields:
            errors.append(
                f"{prefix} is missing fields: "
                + ", ".join(missing_fields)
                + "."
            )
            continue

        presentation = normalize_presentation(
            entry.get("clinical_presentation")
        )

        if presentation is None:
            errors.append(
                f"{prefix} requires a valid clinical presentation."
            )
            continue

        department = entry.get("department")
        speciality = entry.get("speciality")
        protocol_version = entry.get("protocol_version")
        source_reference = entry.get("source_reference")

        for field, value in (
            ("department", department),
            ("speciality", speciality),
            ("protocol_version", protocol_version),
            ("source_reference", source_reference),
        ):
            if not isinstance(value, str) or not value.strip():
                errors.append(
                    f"{prefix} requires a non-empty {field}."
                )

        approval_status = entry.get("approval_status")

        if not isinstance(approval_status, str):
            errors.append(
                f"{prefix} has an invalid approval status."
            )
            continue

        approval_status = approval_status.strip().upper()

        if approval_status not in VALID_APPROVAL_STATUSES:
            errors.append(
                f"{prefix} approval status must be "
                "PENDING, APPROVED, or REJECTED."
            )
            continue

        if presentation in seen_presentations:
            duplicate_presentations.add(presentation)
        else:
            seen_presentations.add(presentation)

        normalized = dict(entry)

        normalized["clinical_presentation"] = presentation
        normalized["department"] = (
            department.strip()
            if isinstance(department, str)
            else department
        )
        normalized["speciality"] = (
            speciality.strip()
            if isinstance(speciality, str)
            else speciality
        )
        normalized["protocol_version"] = (
            protocol_version.strip()
            if isinstance(protocol_version, str)
            else protocol_version
        )
        normalized["source_reference"] = (
            source_reference.strip()
            if isinstance(source_reference, str)
            else source_reference
        )
        normalized["approval_status"] = approval_status

        if approval_status == "APPROVED":

            for field in APPROVAL_EVIDENCE_FIELDS:

                value = entry.get(field)

                if not isinstance(value, str) or not value.strip():
                    errors.append(
                        f"{prefix} is APPROVED but "
                        f"{field} is missing."
                    )

            approval_date = entry.get("approval_date")

            if not _valid_timezone_aware_timestamp(approval_date):
                errors.append(
                    f"{prefix} requires a timezone-aware "
                    "ISO 8601 approval_date."
                )

        normalized_entries.append(normalized)

    for presentation in sorted(duplicate_presentations):
        errors.append(
            f"Duplicate clinical presentation mapping: {presentation}."
        )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "duplicate_presentations": sorted(
            duplicate_presentations
        ),
        "normalized_entries": normalized_entries,
    }


def build_approved_department_mapping(entries):
    """
    Build the mapping accepted by the existing recommendation service.

    Only APPROVED entries with complete validation evidence are included.
    Duplicate presentations are excluded.
    """

    validation = validate_department_registry(entries)

    duplicates = set(
        validation["duplicate_presentations"]
    )

    mapping = {}

    for entry in validation["normalized_entries"]:

        presentation = entry["clinical_presentation"]

        if presentation in duplicates:
            continue

        if entry["approval_status"] != "APPROVED":
            continue

        if not all(
            isinstance(entry.get(field), str)
            and entry[field].strip()
            for field in (
                "clinical_reviewer",
                "clinical_reviewer_role",
                "source_reference",
                "protocol_version",
            )
        ):
            continue

        if not _valid_timezone_aware_timestamp(
            entry.get("approval_date")
        ):
            continue

        # No mapping value is generated or inferred.
        mapping[presentation] = {
            "department": entry["department"],
            "speciality": entry["speciality"],
        }

    return {
        "mapping": mapping,
        "is_valid": validation["is_valid"],
        "errors": validation["errors"],
        "duplicate_presentations": (
            validation["duplicate_presentations"]
        ),
        "approved_mapping_count": len(mapping),
        "clinical_approval_status": "REVIEW_REQUIRED",
    }


def recommend_department_from_registry(
    clinical_presentation,
    registry_entries,
):
    """
    Use only explicitly recorded approved mappings.

    Delegates final lookup to the existing department service.
    """

    from services.department_recommendation_service import (
        recommend_department,
    )

    registry = build_approved_department_mapping(
        registry_entries
    )

    if not registry["mapping"]:
        result = recommend_department(
            clinical_presentation
        )
    else:
        result = recommend_department(
            clinical_presentation,
            approved_mapping=registry["mapping"],
        )

    result["registry_validation_errors"] = registry["errors"]
    result["registry_approval_status"] = (
        registry["clinical_approval_status"]
    )

    return result