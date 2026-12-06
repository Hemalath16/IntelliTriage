
"""
Adult WHO IITT rule evaluation framework.

This module prepares and validates structured clinical observations.

IMPORTANT:
It does not assign RED, YELLOW or GREEN categories.
Automated classification remains disabled until clinical
criteria are verified and approved by a clinical supervisor.
"""

VALID_OBSERVATION_STATUSES = {
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
}


def validate_clinical_observations(clinical_observations):
    """
    Validate the structured clinical observation list.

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
            "observations": []
        }

    normalized_observations = []
    seen_names = set()

    for index, observation in enumerate(clinical_observations):

        if not isinstance(observation, dict):
            errors.append(
                f"Observation at position {index} must be an object."
            )
            continue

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

        value = observation.get("value")
        unit = observation.get("unit")
        notes = observation.get("notes")
        recorded_at = observation.get("recorded_at")

        if value is not None and not isinstance(
            value, (str, int, float, bool)
        ):
            errors.append(
                f"Observation {normalized_name} has an invalid value."
            )

        if unit is not None and not isinstance(unit, str):
            errors.append(
                f"Observation {normalized_name} unit must be text."
            )

        if notes is not None and not isinstance(notes, str):
            errors.append(
                f"Observation {normalized_name} notes must be text."
            )

        if recorded_at is not None and not isinstance(
            recorded_at, str
        ):
            errors.append(
                f"Observation {normalized_name} recorded_at must be text."
            )

        normalized_observations.append({
            "observation_name": normalized_name,
            "status": normalized_status,
            "value": value,
            "unit": unit,
            "notes": notes,
            "recorded_at": recorded_at
        })

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "observations": normalized_observations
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
            )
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
        )
    }
