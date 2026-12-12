"""
IntelliTriage Adult IITT Observation Value Validation.

DRAFT DATA-VALIDATION SERVICE.

Validates:
- Catalogue observation identifiers
- Measurement values and units
- Text values
- Enumerated values
- Missing values for positive observations

This service does not evaluate clinical thresholds.
It does not assign RED, YELLOW, GREEN or urgency.
"""

import math
import re

from services.adult_iitt_observation_catalogue import (
    VALID_OBSERVATION_STATUSES,
    validate_observation_catalogue,
    get_observation_definition,
)


ENUM_VALUES = {
    "burn_depth": {
        "partial_thickness",
        "full_thickness",
    },
    "avpu": {
        "A",
        "V",
        "P",
        "U",
    },
    "pregnancy_status": {
        "PREGNANT",
        "NOT_PREGNANT",
        "UNKNOWN",
        "NOT_APPLICABLE",
    },
}


UNIT_ALIASES = {
    "capillary_refill_time": {
        "second": {"second", "seconds", "sec", "s"},
    },
    "heart_rate": {
        "beats_per_minute": {
            "beats/minute",
            "beat/minute",
            "beats/min",
            "beat/min",
            "bpm",
        },
    },
    "respiratory_rate": {
        "breaths_per_minute": {
            "breaths/minute",
            "breath/minute",
            "breaths/min",
            "breath/min",
        },
    },
    "temperature": {
        "degrees_celsius": {
            "°c",
            "c",
            "celsius",
            "degree celsius",
            "degrees celsius",
        },
    },
    "oxygen_saturation": {
        "percent": {"%", "percent", "percentage"},
    },
    "systolic_bp": {
        "mmhg": {"mmhg", "mm hg"},
    },
    "diastolic_bp": {
        "mmhg": {"mmhg", "mm hg"},
    },
    "burn_body_surface_area_percent": {
        "percent": {"%", "percent", "percentage"},
    },
}


def _is_finite_number(value):
    """Accept finite JSON numeric values, excluding booleans."""

    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    try:
        return math.isfinite(float(value))
    except (ValueError, TypeError, OverflowError):
        return False


def _normalize_unit(value):
    """Normalize a unit string for comparison without converting it."""

    if not isinstance(value, str):
        return None

    normalized = value.strip().lower()

    if not normalized:
        return None

    return re.sub(r"\s+", " ", normalized)


def _validate_measurement(name, item, errors):
    """Validate a measurement observation."""

    value = item.get("value")
    unit = item.get("unit")

    if value is None:
        if item["status"] == "YES":
            errors.append(
                f"{name} is marked YES but has no numeric measurement."
            )
        elif unit is not None:
            errors.append(
                f"{name} has a unit but no measurement value."
            )
        return

    if not _is_finite_number(value):
        errors.append(
            f"{name} value must be a finite JSON number."
        )
        return

    normalized_unit = _normalize_unit(unit)

    if normalized_unit is None:
        errors.append(
            f"{name} requires a measurement unit."
        )
        return

    aliases = UNIT_ALIASES.get(name)

    # For measurements without a fixed catalogue unit,
    # retain the supplied unit without converting it.
    if aliases is None:
        return

    accepted_units = set()

    for aliases_for_unit in aliases.values():
        accepted_units.update(aliases_for_unit)

    if normalized_unit not in accepted_units:
        expected = ", ".join(sorted(accepted_units))

        errors.append(
            f"{name} has unsupported unit '{unit}'. "
            f"Accepted units: {expected}."
        )


def _validate_text(name, item, errors):
    """Validate a text observation."""

    value = item.get("value")

    if value is None:
        if item["status"] == "YES":
            errors.append(
                f"{name} is marked YES but has no text value."
            )
        return

    if not isinstance(value, str):
        errors.append(
            f"{name} value must be text."
        )
        return

    if item["status"] == "YES" and not value.strip():
        errors.append(
            f"{name} is marked YES but its text value is empty."
        )


def _validate_enum(name, item, errors):
    """Validate an enumerated observation."""

    value = item.get("value")

    if value is None:
        if item["status"] == "YES":
            errors.append(
                f"{name} is marked YES but has no enum value."
            )
        return

    if not isinstance(value, str):
        errors.append(
            f"{name} value must be text from its allowed enum values."
        )
        return

    normalized_value = value.strip().lower()
    allowed = ENUM_VALUES.get(name)

    if allowed is None:
        errors.append(
            f"{name} does not have a configured enum definition."
        )
        return

    normalized_allowed = {
        allowed_value.lower()
        for allowed_value in allowed
    }

    if normalized_value not in normalized_allowed:
        errors.append(
            f"{name} has unsupported value '{value}'. "
            f"Allowed values: {', '.join(sorted(allowed))}."
        )


def validate_observation_values(clinical_observations):
    """
    Validate catalogue identifiers and typed observation values.

    No clinical thresholds are evaluated.
    No unit conversions are performed.
    Original numeric values and units are preserved.
    """

    catalogue_result = validate_observation_catalogue(
        clinical_observations
    )

    errors = list(catalogue_result.get("errors", []))

    normalized_observations = catalogue_result.get(
        "normalized_observations", []
    )

    for item in normalized_observations:

        name = item["observation_name"]
        definition = get_observation_definition(name)

        if definition is None:
            continue

        data_type = definition.get("data_type", "status")

        if data_type == "measurement":
            _validate_measurement(name, item, errors)

        elif data_type == "text":
            _validate_text(name, item, errors)

        elif data_type == "enum":
            _validate_enum(name, item, errors)

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "normalized_observations": normalized_observations,
        "unknown_observations": catalogue_result.get(
            "unknown_observations", []
        ),
        "duplicate_observations": catalogue_result.get(
            "duplicate_observations", []
        ),
        "supported_statuses": list(
            VALID_OBSERVATION_STATUSES
        ),
        "clinical_approval_status": "PENDING",
        "classification_enabled": False,
    }