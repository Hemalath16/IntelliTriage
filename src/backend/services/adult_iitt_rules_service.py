
"""
Adult WHO IITT rule evaluation framework.

This module prepares and validates structured clinical observations.

IMPORTANT:
It does not assign RED, YELLOW or GREEN categories.

Automated classification remains disabled until clinical
criteria are verified and approved by a clinical supervisor.
"""

from datetime import datetime


VALID_OBSERVATION_STATUSES = {
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
}


def _is_valid_iso_datetime(value):
    """Check whether a value is a valid ISO date-time string."""

    if not isinstance(value, str) or not value.strip():
        return False

    try:
        datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
        return True
    except ValueError:
        return False


def validate_clinical_observations(clinical_observations):
    """
    Validate and normalize the structured clinical observation list.

    Expected format:

    [
        {
            "observation_name": "respiratory_distress",
            "status": "YES",
            "value": None,
            "unit": None,
            "notes": "Clinical notes",
            "recorded_at": None
        }
    ]

    Missing observations are never interpreted as negative.
    """

    errors = []

    if not isinstance(clinical_observations, list):
        return {
            "is_valid": False,
            "errors": [
                "Clinical observations must be provided as a list."
            ],
            "observations": [],
        }

    normalized_observations = []
    seen_names = set()

    for index, observation in enumerate(clinical_observations):

        if not isinstance(observation, dict):
            errors.append(
                f"Observation at position {index} must be an object."
            )
            continue

        # 1. Validate observation name.
        name = observation.get("observation_name")

        if not isinstance(name, str) or not name.strip():
            errors.append(
                f"Observation at position {index} "
                "requires observation_name."
            )
            continue

        normalized_name = name.strip().lower()

        if normalized_name in seen_names:
            errors.append(
                f"Duplicate observation: {normalized_name}."
            )
            continue

        seen_names.add(normalized_name)

        # 2. Validate observation status.
        status = observation.get("status")

        if not isinstance(status, str):
            errors.append(
                f"Observation {normalized_name} requires a status."
            )
            continue

        normalized_status = status.strip().upper()

        if normalized_status not in VALID_OBSERVATION_STATUSES:
            errors.append(
                f"Observation {normalized_name} has an invalid status."
            )
            continue

        # 3. Validate optional observation value.
        value = observation.get("value")

        if value is not None and not isinstance(
            value, (str, int, float, bool)
        ):
            errors.append(
                f"Observation {normalized_name} has an invalid value."
            )

        # 4. Validate optional unit.
        unit = observation.get("unit")

        if unit is not None and not isinstance(unit, str):
            errors.append(
                f"Observation {normalized_name} unit must be text."
            )

        # 5. Validate optional notes.
        notes = observation.get("notes")

        if notes is not None and not isinstance(notes, str):
            errors.append(
                f"Observation {normalized_name} notes must be text."
            )

        # 6. Validate optional recording date and time.
        recorded_at = observation.get("recorded_at")

        if recorded_at is not None:
            if not _is_valid_iso_datetime(recorded_at):
                errors.append(
                    f"Observation {normalized_name} recorded_at "
                    "must be a valid ISO date-time string."
                )

        # 7. Retain normalized observation data.
        normalized_observations.append({
            "observation_name": normalized_name,
            "status": normalized_status,
            "value": value,
            "unit": unit,
            "notes": notes,
            "recorded_at": (
                recorded_at.strip()
                if isinstance(recorded_at, str)
                else recorded_at
            ),
        })

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "observations": normalized_observations,
    }


def evaluate_adult_iitt_rules(clinical_observations):
    """
    Prepare adult IITT observations for future approved rule evaluation.

    This function deliberately does not classify clinical urgency.
    """

    validation = validate_clinical_observations(
        clinical_observations
    )

    if not validation["is_valid"]:
        return {
            "category": None,
            "urgency_level": None,
            "evaluation_status": "incomplete",
            "requires_clinician_review": True,
            "validation_errors": validation["errors"],
            "observations": validation["observations"],
            "reason": (
                "Clinical observations are missing or invalid. "
                "No clinical classification was performed."
            ),
        }

    return {
        "category": None,
        "urgency_level": None,
        "evaluation_status": "awaiting_clinical_approval",
        "requires_clinician_review": True,
        "validation_errors": [],
        "observations": validation["observations"],
        "reason": (
            "Observation data has been validated and retained. "
            "Automated WHO IITT classification remains disabled "
            "pending clinical verification and supervisor approval."
        ),
    }
