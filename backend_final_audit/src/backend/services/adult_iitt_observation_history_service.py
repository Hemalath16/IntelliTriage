
"""
Adult IITT observation history and reassessment service.

Proposed data contract:
- Repeated observation codes are allowed within a visit.
- Every observation belongs to an assessment.
- Every record retains its own timestamp and recorder.
- Earlier records remain available as history.
- The latest unambiguous record is selected for the requested assessment.

This service does not modify the database or assign clinical urgency.
The proposed contract must be confirmed with the backend developer.
"""

from datetime import datetime


VALID_STATUSES = {
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
}


def _parse_timestamp(value):
    """Parse a timezone-aware ISO 8601 timestamp."""

    if not isinstance(value, str) or not value.strip():
        return None

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None

        return parsed

    except (ValueError, OverflowError):
        return None


def _clean_text(value):
    if isinstance(value, str) and value.strip():
        return value.strip()

    return None


def validate_observation_history(records):
    """
    Validate historical observation records.

    Repeated observation codes are deliberately permitted.

    Required fields:
        visit_id
        assessment_id
        observation_code (or observation_name during migration)
        status
        recorded_at
        recorded_by
    """

    if not isinstance(records, list):
        return {
            "is_valid": False,
            "errors": ["Observation history must be a list."],
            "records": [],
        }

    errors = []
    normalized = []

    for index, record in enumerate(records):
        prefix = f"Observation record {index}"

        if not isinstance(record, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        visit_id = _clean_text(record.get("visit_id"))
        assessment_id = _clean_text(record.get("assessment_id"))
        recorded_by = _clean_text(record.get("recorded_by"))

        observation_code = (
            _clean_text(record.get("observation_code"))
            or _clean_text(record.get("observation_name"))
        )

        if not visit_id:
            errors.append(f"{prefix} requires visit_id.")

        if not assessment_id:
            errors.append(f"{prefix} requires assessment_id.")

        if not observation_code:
            errors.append(
                f"{prefix} requires observation_code."
            )

        if not recorded_by:
            errors.append(f"{prefix} requires recorded_by.")

        status = record.get("status")

        if not isinstance(status, str):
            errors.append(f"{prefix} requires a valid status.")
            normalized_status = None
        else:
            normalized_status = status.strip().upper()

            if normalized_status not in VALID_STATUSES:
                errors.append(
                    f"{prefix} status must be YES, NO, "
                    "NOT_ASSESSED, or UNKNOWN."
                )

        recorded_at = record.get("recorded_at")
        parsed_timestamp = _parse_timestamp(recorded_at)

        if parsed_timestamp is None:
            errors.append(
                f"{prefix} recorded_at must be a timezone-aware "
                "ISO 8601 timestamp."
            )

        value = record.get("value")
        unit = record.get("unit")
        notes = record.get("notes")

        if value is not None and not isinstance(
            value, (str, int, float, bool)
        ):
            errors.append(f"{prefix} value must be a simple value.")

        if isinstance(value, float):
            import math

            if not math.isfinite(value):
                errors.append(f"{prefix} value must be finite.")

        if unit is not None and not isinstance(unit, str):
            errors.append(f"{prefix} unit must be text.")

        if notes is not None and not isinstance(notes, str):
            errors.append(f"{prefix} notes must be text.")

        if (
            visit_id
            and assessment_id
            and observation_code
            and recorded_by
            and normalized_status
            and parsed_timestamp
        ):
            normalized_record = dict(record)

            normalized_record.update({
                "visit_id": visit_id,
                "assessment_id": assessment_id,
                "observation_code": observation_code.strip().lower(),
                "status": normalized_status,
                "recorded_at": recorded_at.strip(),
                "recorded_by": recorded_by,
            })

            normalized.append(normalized_record)

    return {
        "is_valid": not errors,
        "errors": errors,
        "records": normalized if not errors else [],
    }


def build_current_observation_snapshot(
    records,
    visit_id,
    assessment_id,
):
    """
    Select the latest observation for each code within one assessment.

    History from other assessments is never mixed into the snapshot.

    If multiple records have the same latest timestamp but conflicting
    findings, that observation is excluded from current_observations
    and returned in conflicting_observations.
    """

    validation = validate_observation_history(records)

    if not validation["is_valid"]:
        return {
            "is_valid": False,
            "errors": validation["errors"],
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "history": [],
            "current_observations": [],
            "conflicting_observations": [],
        }

    if not _clean_text(visit_id) or not _clean_text(assessment_id):
        return {
            "is_valid": False,
            "errors": [
                "A valid visit_id and assessment_id are required."
            ],
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "history": [],
            "current_observations": [],
            "conflicting_observations": [],
        }

    selected_history = [
        record
        for record in validation["records"]
        if (
            record["visit_id"] == visit_id
            and record["assessment_id"] == assessment_id
        )
    ]

    grouped = {}

    for record in selected_history:
        grouped.setdefault(
            record["observation_code"], []
        ).append(record)

    current_observations = []
    conflicts = []

    for observation_code, group in grouped.items():
        timestamped = [
            (_parse_timestamp(item["recorded_at"]), item)
            for item in group
        ]

        latest_time = max(
            item[0] for item in timestamped
        )

        latest_records = [
            item
            for timestamp, item in timestamped
            if timestamp == latest_time
        ]

        # Equal timestamps are considered conflicting only when
        # their actual finding data differs.
        signatures = {
            (
                item.get("status"),
                repr(item.get("value")),
                item.get("unit"),
            )
            for item in latest_records
        }

        if len(signatures) > 1:
            conflicts.append({
                "observation_code": observation_code,
                "reason": "Conflicting findings have the same latest timestamp.",
                "records": latest_records,
            })
            continue

        current_observations.append(latest_records[0])

    current_observations.sort(
        key=lambda item: item["observation_code"]
    )

    conflicts.sort(
        key=lambda item: item["observation_code"]
    )

    selected_history.sort(
        key=lambda item: (
            _parse_timestamp(item["recorded_at"]),
            item["observation_code"],
        )
    )

    return {
        "is_valid": True,
        "errors": [],
        "visit_id": visit_id,
        "assessment_id": assessment_id,
        "history": selected_history,
        "current_observations": current_observations,
        "conflicting_observations": conflicts,
        "history_record_count": len(selected_history),
        "current_observation_count": len(current_observations),
    }
