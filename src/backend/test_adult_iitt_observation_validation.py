from services.adult_iitt_observation_validation_service import (
    validate_observation_values,
)


def validate(observations):
    return validate_observation_values(observations)


def test_valid_capillary_refill_measurement():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": 4,
            "unit": "seconds",
        }
    ])

    assert result["is_valid"] is True


def test_capillary_refill_accepts_seconds_alias():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": 4,
            "unit": "sec",
        }
    ])

    assert result["is_valid"] is True


def test_measurement_rejects_unsupported_unit():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": 4,
            "unit": "minutes",
        }
    ])

    assert result["is_valid"] is False
    assert any(
        "unsupported unit" in error
        for error in result["errors"]
    )


def test_measurement_rejects_numeric_string():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": "4",
            "unit": "seconds",
        }
    ])

    assert result["is_valid"] is False


def test_measurement_rejects_boolean_value():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": True,
            "unit": "seconds",
        }
    ])

    assert result["is_valid"] is False


def test_measurement_rejects_missing_value_when_yes():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": None,
            "unit": "seconds",
        }
    ])

    assert result["is_valid"] is False


def test_measurement_rejects_missing_unit():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": 4,
            "unit": None,
        }
    ])

    assert result["is_valid"] is False


def test_negative_measurement_status_can_have_no_value():
    result = validate([
        {
            "observation_name": "capillary_refill_time",
            "status": "NO",
            "value": None,
            "unit": None,
        }
    ])

    assert result["is_valid"] is True


def test_temperature_accepts_celsius_unit():
    result = validate([
        {
            "observation_name": "temperature",
            "status": "YES",
            "value": 37,
            "unit": "°C",
        }
    ])

    assert result["is_valid"] is True


def test_temperature_rejects_fahrenheit_without_conversion():
    result = validate([
        {
            "observation_name": "temperature",
            "status": "YES",
            "value": 98.6,
            "unit": "Fahrenheit",
        }
    ])

    assert result["is_valid"] is False


def test_heart_rate_accepts_bpm():
    result = validate([
        {
            "observation_name": "heart_rate",
            "status": "YES",
            "value": 90,
            "unit": "bpm",
        }
    ])

    assert result["is_valid"] is True


def test_oxygen_saturation_accepts_percentage():
    result = validate([
        {
            "observation_name": "oxygen_saturation",
            "status": "YES",
            "value": 98,
            "unit": "%",
        }
    ])

    assert result["is_valid"] is True


def test_burn_surface_area_accepts_percent_alias():
    result = validate([
        {
            "observation_name": "burn_body_surface_area_percent",
            "status": "YES",
            "value": 16,
            "unit": "percentage",
        }
    ])

    assert result["is_valid"] is True


def test_burn_surface_area_rejects_wrong_unit():
    result = validate([
        {
            "observation_name": "burn_body_surface_area_percent",
            "status": "YES",
            "value": 16,
            "unit": "seconds",
        }
    ])

    assert result["is_valid"] is False


def test_blood_glucose_preserves_supplied_unit():
    result = validate([
        {
            "observation_name": "blood_glucose",
            "status": "YES",
            "value": 90,
            "unit": "mg/dL",
        }
    ])

    assert result["is_valid"] is True

    item = result["normalized_observations"][0]

    assert item["value"] == 90
    assert item["unit"] == "mg/dL"


def test_blood_glucose_requires_unit_when_value_is_present():
    result = validate([
        {
            "observation_name": "blood_glucose",
            "status": "YES",
            "value": 90,
            "unit": None,
        }
    ])

    assert result["is_valid"] is False


def test_burn_depth_accepts_partial_thickness():
    result = validate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "partial_thickness",
        }
    ])

    assert result["is_valid"] is True


def test_burn_depth_accepts_full_thickness():
    result = validate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "full_thickness",
        }
    ])

    assert result["is_valid"] is True


def test_burn_depth_rejects_unknown_enum():
    result = validate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "third_degree",
        }
    ])

    assert result["is_valid"] is False


def test_avpu_accepts_valid_enum():
    result = validate([
        {
            "observation_name": "avpu",
            "status": "YES",
            "value": "A",
        }
    ])

    assert result["is_valid"] is True


def test_avpu_rejects_invalid_enum():
    result = validate([
        {
            "observation_name": "avpu",
            "status": "YES",
            "value": "X",
        }
    ])

    assert result["is_valid"] is False


def test_text_observation_accepts_text_value():
    result = validate([
        {
            "observation_name": "suspected_substance",
            "status": "YES",
            "value": "Recorded substance",
        }
    ])

    assert result["is_valid"] is True


def test_text_observation_rejects_numeric_value():
    result = validate([
        {
            "observation_name": "suspected_substance",
            "status": "YES",
            "value": 123,
        }
    ])

    assert result["is_valid"] is False


def test_text_observation_rejects_empty_positive_value():
    result = validate([
        {
            "observation_name": "suspected_substance",
            "status": "YES",
            "value": "  ",
        }
    ])

    assert result["is_valid"] is False


def test_text_observation_requires_value_when_yes():
    result = validate([
        {
            "observation_name": "suspected_substance",
            "status": "YES",
            "value": None,
        }
    ])

    assert result["is_valid"] is False


def test_unknown_observation_is_rejected():
    result = validate([
        {
            "observation_name": "unknown_observation",
            "status": "YES",
        }
    ])

    assert result["is_valid"] is False
    assert "unknown_observation" in result["unknown_observations"]


def test_duplicate_observation_is_rejected():
    result = validate([
        {
            "observation_name": "stridor",
            "status": "YES",
        },
        {
            "observation_name": "stridor",
            "status": "NO",
        },
    ])

    assert result["is_valid"] is False
    assert "stridor" in result["duplicate_observations"]


def test_original_measurement_is_preserved():
    result = validate([
        {
            "observation_name": "temperature",
            "status": "YES",
            "value": 37.5,
            "unit": "Celsius",
        }
    ])

    assert result["is_valid"] is True

    item = result["normalized_observations"][0]

    assert item["value"] == 37.5
    assert item["unit"] == "Celsius"


def test_validation_never_enables_classification():
    result = validate([
        {
            "observation_name": "stridor",
            "status": "YES",
        }
    ])

    assert result["classification_enabled"] is False
    assert result["clinical_approval_status"] == "PENDING"