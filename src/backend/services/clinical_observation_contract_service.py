"""Adapter between Supabase clinical_observations and Adult IITT history.

Repeated rows are preserved in history and reduced to one latest,
unambiguous observation per code for the requested assessment.
"""

from services.adult_iitt_observation_history_service import (
    build_current_observation_snapshot,
)


ALLOWED_VALUE_TYPES = {"BOOLEAN", "NUMERIC", "TEXT"}


def build_current_observation_snapshot_from_database_rows(
    database_rows,
    visit_id,
    assessment_id,
):
    if not isinstance(database_rows, list):
        return {
            "is_valid": False,
            "errors": ["Database observation rows must be a list."],
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "history": [],
            "current_observations": [],
            "conflicting_observations": [],
        }

    normalized_rows = []
    errors = []

    for index, row in enumerate(database_rows):
        if not isinstance(row, dict):
            errors.append(f"Database observation row {index} must be an object.")
            continue

        value_type = row.get("value_type")
        if not isinstance(value_type, str) or value_type.upper() not in ALLOWED_VALUE_TYPES:
            errors.append(f"Database observation row {index} has an invalid value_type.")
            continue
        value_type = value_type.upper()

        code = row.get("observation_code")
        if not isinstance(code, str) or not code.strip():
            errors.append(f"Database observation row {index} requires observation_code.")
            continue

        if value_type == "BOOLEAN":
            value = row.get("boolean_value")
        elif value_type == "NUMERIC":
            value = row.get("numeric_value")
        else:
            value = row.get("text_value")

        normalized_rows.append({
            "visit_id": row.get("visit_id"),
            "assessment_id": row.get("assessment_id"),
            "observation_code": code.strip().lower(),
            # Use the canonical observation_code as the rules-engine key.
            # Keep any human-readable database label separately for display.
            "observation_name": code.strip().lower(),
            "observation_label": row.get("observation_name"),
            "value_type": value_type,
            "status": row.get("status"),
            "value": value,
            "unit": row.get("unit"),
            "notes": row.get("notes"),
            "recorded_at": row.get("recorded_at"),
            "recorded_by": row.get("recorded_by"),
        })

    if errors:
        return {
            "is_valid": False,
            "errors": errors,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "history": [],
            "current_observations": [],
            "conflicting_observations": [],
        }

    snapshot = build_current_observation_snapshot(
        normalized_rows,
        visit_id,
        assessment_id,
    )

    # Keep both the canonical code and a human-readable observation name.
    for observation in snapshot.get("current_observations", []):
        observation.setdefault(
            "observation_name",
            observation.get("observation_code"),
        )

    return snapshot
