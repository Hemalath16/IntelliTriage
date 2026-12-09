
"""
Adult WHO IITT input validation.

Validates patient information, symptoms, vital signs and
structured clinical observations.

This module performs data validation only.
It does not diagnose or assign RED, YELLOW or GREEN.
"""

import math
from datetime import datetime


# Core observations used for adult IITT high-risk vital-sign checks.
REQUIRED_VITALS = [
    "heart_rate",
    "respiratory_rate",
    "temperature",
    "oxygen_saturation",
]

# Blood pressure is additionally required when the patient
# is recorded as pregnant.
PREGNANCY_REQUIRED_VITALS = [
    "systolic_bp",
    "diastolic_bp",
]

VALID_AVPU_VALUES = [
    "A",
    "V",
    "P",
    "U",
]

VALID_OBSERVATION_STATUSES = [
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
]

VALID_PREGNANCY_STATUSES = [
    "PREGNANT",
    "NOT_PREGNANT",
    "UNKNOWN",
    "NOT_ASSESSED",
    "NOT_APPLICABLE",
]


def _is_numeric(value):
    """Return True only for finite numeric values."""

    if isinstance(value, bool):
        return False

    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _is_valid_iso_datetime(value):
    """
    Validate a timezone-aware ISO 8601 date-time string.

    Date-only values and timestamps without a timezone are rejected.
    Example accepted value: 2026-12-07T15:30:00+05:30
    """

    if not isinstance(value, str) or not value.strip():
        return False

    timestamp = value.strip()

    # A date alone is not a date-time.
    if "T" not in timestamp.upper():
        return False

    try:
        parsed = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        # Require an explicit timezone offset.
        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )

    except (ValueError, OverflowError):
        return False


def _validate_observations(clinical_observations, errors, missing):
    """
    Validate structured clinical observations.

    Expected format:

    [
        {
            "observation_name": "respiratory_distress",
            "status": "YES",
            "value": None,
            "unit": None,
            "notes": "Accessory muscle use observed",
            "recorded_at": None
        }
    ]

    Missing observations are not interpreted as negative.
    """

    if clinical_observations is None:
        return

    if not isinstance(clinical_observations, list):
        errors.append("Clinical observations must be a list.")
        return

    seen_names = set()

    for index, observation in enumerate(clinical_observations):

        prefix = f"Clinical observation at position {index}"

        if not isinstance(observation, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        # Validate observation name.
        name = observation.get("observation_name")

        if not isinstance(name, str) or not name.strip():
            errors.append(
                f"{prefix} requires a valid observation_name."
            )
            continue

        normalized_name = name.strip().lower()

        if normalized_name in seen_names:
            errors.append(
                f"Duplicate clinical observation: {normalized_name}."
            )
        else:
            seen_names.add(normalized_name)

        # Validate observation status.
        status = observation.get("status")

        if not isinstance(status, str):
            errors.append(
                f"{prefix} requires a valid observation status."
            )
        elif status.strip().upper() not in VALID_OBSERVATION_STATUSES:
            errors.append(
                f"{prefix} status must be YES, NO, "
                "NOT_ASSESSED, or UNKNOWN."
            )

        # Validate optional value.
        value = observation.get("value")

        if value is not None and not isinstance(
            value, (str, int, float, bool)
        ):
            errors.append(
                f"{prefix} value must be a simple data value."
            )

        # Validate optional unit.
        unit = observation.get("unit")

        if unit is not None and not isinstance(unit, str):
            errors.append(
                f"{prefix} unit must be text."
            )

        # Validate optional notes.
        notes = observation.get("notes")

        if notes is not None and not isinstance(notes, str):
            errors.append(
                f"{prefix} notes must be text."
            )

        # Validate optional recording date and time.
        recorded_at = observation.get("recorded_at")

        if recorded_at is not None:
            if not _is_valid_iso_datetime(recorded_at):
                errors.append(
                    f"{prefix} recorded_at must be a valid "
                    "timezone-aware ISO 8601 date-time string."
                )


def validate_adult_iitt_input(
    patient,
    symptoms,
    vital_signs,
    clinical_observations=None,
):
    """
    Validate adult IITT assessment input.

    The fourth argument is optional to preserve compatibility
    with existing calls using three arguments.

    This function validates input only. It does not perform
    clinical urgency classification.
    """

    errors = []
    missing = []

    # 1. Validate patient information.
    if not isinstance(patient, dict):
        return {
            "is_valid": False,
            "errors": [
                "Patient information must be an object."
            ],
            "missing_information": [],
        }

    # 2. Validate patient age.
    age = patient.get("age")

    if not _is_numeric(age):
        errors.append(
            "A valid whole-number patient age is required."
        )
    else:
        numeric_age = float(age)

        if not numeric_age.is_integer():
            errors.append(
                "Patient age must be a whole number."
            )
        elif numeric_age < 12:
            errors.append(
                "The adult IITT assessment supports patients "
                "aged 12 years and above."
            )

    # 3. Validate pregnancy status when supplied.
    pregnancy_status = patient.get("pregnancy_status")

    normalized_pregnancy_status = None

    if pregnancy_status is not None:

        if not isinstance(pregnancy_status, str):
            errors.append(
                "Pregnancy status must be PREGNANT, NOT_PREGNANT, "
                "UNKNOWN, NOT_ASSESSED, or NOT_APPLICABLE."
            )
        else:
            normalized_pregnancy_status = (
                pregnancy_status.strip().upper()
            )

            if (
                normalized_pregnancy_status
                not in VALID_PREGNANCY_STATUSES
            ):
                errors.append(
                    "Pregnancy status must be PREGNANT, NOT_PREGNANT, "
                    "UNKNOWN, NOT_ASSESSED, or NOT_APPLICABLE."
                )

    # 4. Validate symptoms.
    if not isinstance(symptoms, list) or not symptoms:
        missing.append("Symptoms")

    elif not any(
        isinstance(item, dict)
        and isinstance(item.get("symptom_name"), str)
        and item["symptom_name"].strip()
        for item in symptoms
    ):
        missing.append("Main symptom")

    # 5. Validate vital signs.
    if not isinstance(vital_signs, dict):
        errors.append(
            "Vital signs must be an object."
        )
        vital_signs = {}

    required_vitals = list(REQUIRED_VITALS)

    if normalized_pregnancy_status == "PREGNANT":
        required_vitals.extend(PREGNANCY_REQUIRED_VITALS)

    for field in required_vitals:

        value = vital_signs.get(field)

        if value is None or value == "":
            missing.append(field)

        elif not _is_numeric(value):
            errors.append(
                f"{field} must be a valid numeric value."
            )

    # 6. Validate AVPU.
    avpu = vital_signs.get("avpu")

    if avpu is None or avpu == "":
        missing.append("avpu")

    elif (
        not isinstance(avpu, str)
        or avpu.strip().upper() not in VALID_AVPU_VALUES
    ):
        errors.append(
            "avpu must be A, V, P, or U."
        )

    # 7. Validate structured clinical observations.
    _validate_observations(
        clinical_observations,
        errors,
        missing,
    )

    return {
        "is_valid": not errors and not missing,
        "errors": errors,
        "missing_information": missing,
    }
