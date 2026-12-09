
"""
Adult WHO IITT input validation.

Validates patient information, symptoms, vital signs and
structured clinical observations.

This module performs data validation only.
It does not diagnose or assign RED, YELLOW or GREEN.
"""

import math
from datetime import datetime


REQUIRED_VITALS = [
    "heart_rate",
    "respiratory_rate",
    "temperature",
    "oxygen_saturation",
]

PREGNANCY_REQUIRED_VITALS = [
    "systolic_bp",
    "diastolic_bp",
]

VALID_AVPU_VALUES = ["A", "V", "P", "U"]

VALID_OBSERVATION_STATUSES = [
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
]

VALID_OBSERVATION_VALUE_TYPES = [
    "BOOLEAN",
    "NUMERIC",
    "TEXT",
]

VALID_PREGNANCY_STATUSES = [
    "PREGNANT",
    "NOT_PREGNANT",
    "UNKNOWN",
    "NOT_ASSESSED",
<<<<<<< HEAD
]

VALID_PREGNANCY_EVIDENCE_SOURCES = [
    "REPORTED",
    "TEST_CONFIRMED",
    "CLINICIAN_CONFIRMED",
    "UNKNOWN",
=======
    "NOT_APPLICABLE",
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
]


def _is_numeric(value):
    """Return True only for finite numeric values."""

    if isinstance(value, bool):
        return False

    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


<<<<<<< HEAD
def _validate_observations(clinical_observations, errors):
=======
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
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948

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

        observation_code = observation.get("observation_code")
        observation_name = observation.get("observation_name")

        if (
            not isinstance(observation_code, str)
            or not observation_code.strip()
        ):
            errors.append(
                f"{prefix} requires a valid observation_code."
            )
            continue

        # observation_name is optional in the nurse API.
        # Use observation_code as the validation identifier when absent.
        if observation_name is not None:

            if (
                not isinstance(observation_name, str)
                or not observation_name.strip()
            ):
                errors.append(
                    f"{prefix} observation_name must be non-empty text "
                    "when provided."
                )
                continue

            normalized_name = observation_name.strip().lower()

        else:
            normalized_name = observation_code.strip().lower()

        # Existing duplicate restriction retained temporarily.
        # Final duplicate policy requires clinical-team confirmation.
        if normalized_name in seen_names:
            errors.append(
                f"Duplicate clinical observation: {normalized_name}."
            )
        else:
            seen_names.add(normalized_name)

        value_type = observation.get("value_type")

        if (
            not isinstance(value_type, str)
            or value_type.upper() not in VALID_OBSERVATION_VALUE_TYPES
        ):
            errors.append(
                f"{prefix} value_type must be BOOLEAN, NUMERIC, or TEXT."
            )
            continue

        value_type = value_type.upper()

        status = observation.get("status")

        if (
            not isinstance(status, str)
            or status.upper() not in VALID_OBSERVATION_STATUSES
        ):
            errors.append(
                f"{prefix} status must be YES, NO, "
                "NOT_ASSESSED, or UNKNOWN."
            )
            continue

        status = status.upper()
        value = observation.get("value")

        if status in ["NOT_ASSESSED", "UNKNOWN"]:

            if value is not None:
                errors.append(
                    f"{prefix} must not contain a value when "
                    "status is NOT_ASSESSED or UNKNOWN."
                )

        elif value_type == "BOOLEAN":

            if status == "YES" and value is not True:
                errors.append(
                    f"{prefix} BOOLEAN YES requires a true value."
                )

            elif status == "NO" and value is not False:
                errors.append(
                    f"{prefix} BOOLEAN NO requires a false value."
                )

        elif value_type == "NUMERIC":

            if status == "YES" and not _is_numeric(value):
                errors.append(
                    f"{prefix} NUMERIC YES requires a finite numeric value."
                )

            elif status == "NO" and value is not None:
                errors.append(
                    f"{prefix} NUMERIC NO must not contain a value."
                )

        elif value_type == "TEXT":

            if (
                status == "YES"
                and (
                    not isinstance(value, str)
                    or not value.strip()
                )
            ):
                errors.append(
                    f"{prefix} TEXT YES requires a non-empty text value."
                )

            elif status == "NO" and value is not None:
                errors.append(
                    f"{prefix} TEXT NO must not contain a value."
                )

        unit = observation.get("unit")

        if unit is not None and not isinstance(unit, str):
            errors.append(f"{prefix} unit must be text.")

        notes = observation.get("notes")

        if notes is not None and not isinstance(notes, str):
            errors.append(f"{prefix} notes must be text.")

        recorded_at = observation.get("recorded_at")

        if recorded_at is not None:

            if not isinstance(recorded_at, str):
                errors.append(
<<<<<<< HEAD
                    f"{prefix} recorded_at must be an ISO date-time string."
=======
                    f"{prefix} recorded_at must be a valid "
                    "timezone-aware ISO 8601 date-time string."
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
                )
            else:
                try:
                    datetime.fromisoformat(
                        recorded_at.replace("Z", "+00:00")
                    )
                except ValueError:
                    errors.append(
                        f"{prefix} recorded_at is not a valid date-time."
                    )


def _validate_pregnancy(patient, errors):

    pregnancy_status = patient.get("pregnancy_status")
    evidence_source = patient.get("pregnancy_evidence_source")

    if pregnancy_status is None:
        return None

    if (
        not isinstance(pregnancy_status, str)
        or pregnancy_status.upper() not in VALID_PREGNANCY_STATUSES
    ):
        errors.append(
            "Pregnancy status must be PREGNANT, NOT_PREGNANT, "
            "UNKNOWN, or NOT_ASSESSED."
        )
        return None

    pregnancy_status = pregnancy_status.upper()

    if evidence_source is not None:

        if (
            not isinstance(evidence_source, str)
            or evidence_source.upper()
            not in VALID_PREGNANCY_EVIDENCE_SOURCES
        ):
            errors.append("Invalid pregnancy evidence source.")
            return pregnancy_status

        evidence_source = evidence_source.upper()

        if pregnancy_status in ["UNKNOWN", "NOT_ASSESSED"]:

            if evidence_source != "UNKNOWN":
                errors.append(
                    "UNKNOWN or NOT_ASSESSED pregnancy status "
                    "requires UNKNOWN evidence source."
                )

        elif evidence_source == "UNKNOWN":
            errors.append(
                "A known pregnancy status requires an evidence source."
            )

    return pregnancy_status


def validate_adult_iitt_input(
    patient,
    symptoms,
    vital_signs,
    clinical_observations=None,
):
    """
    Validate adult IITT assessment input.

    This function validates input only.
    It does not perform clinical classification.
    """

    errors = []
    missing = []

    # 1. Validate patient information.

    if not isinstance(patient, dict):
        return {
            "is_valid": False,
            "errors": ["Patient information must be an object."],
            "missing_information": [],
        }

    age = patient.get("age")

    if not _is_numeric(age):
        errors.append(
            "A valid whole-number patient age is required."
        )
    else:
        numeric_age = float(age)

        if not numeric_age.is_integer():
            errors.append("Patient age must be a whole number.")

        elif numeric_age < 12:
            errors.append(
                "The adult IITT assessment supports patients "
                "aged 12 years and above."
            )

    # 2. Validate pregnancy information.

    pregnancy_status = _validate_pregnancy(patient, errors)

    # 3. Validate symptoms.

<<<<<<< HEAD
=======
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
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
    if not isinstance(symptoms, list) or not symptoms:
        missing.append("Symptoms")

    elif not any(
        isinstance(item, dict)
        and isinstance(item.get("symptom_name"), str)
        and item["symptom_name"].strip()
        for item in symptoms
    ):
        missing.append("Main symptom")

    # 4. Validate vital signs.

    if not isinstance(vital_signs, dict):
        errors.append("Vital signs must be an object.")
        vital_signs = {}

    required_vitals = list(REQUIRED_VITALS)

    if pregnancy_status == "PREGNANT":
        required_vitals.extend(PREGNANCY_REQUIRED_VITALS)

    for field in required_vitals:

        value = vital_signs.get(field)

        if value is None or value == "":
            missing.append(field)

        elif not _is_numeric(value):
            errors.append(
                f"{field} must be a valid numeric value."
            )

    # 5. Validate AVPU.

    avpu = vital_signs.get("avpu")

    if avpu is None or avpu == "":
        missing.append("avpu")

    elif (
        not isinstance(avpu, str)
        or avpu.upper() not in VALID_AVPU_VALUES
    ):
        errors.append("avpu must be A, V, P, or U.")

    # 6. Validate structured clinical observations.

    _validate_observations(
        clinical_observations,
        errors,
    )

    return {
        "is_valid": not errors and not missing,
        "errors": errors,
        "missing_information": missing,
    }
