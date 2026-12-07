
from services.adult_iitt_rules_service import (
    validate_clinical_observations,
    evaluate_adult_iitt_rules,
)


def test_valid_observation_is_normalized():
    observations = [
        {
            "observation_name": " Respiratory_Distress ",
            "status": " yes ",
            "value": None,
            "unit": None,
            "notes": "Observed",
            "recorded_at": None,
        }
    ]

    result = validate_clinical_observations(observations)

    assert result["is_valid"] is True
    assert result["observations"][0]["observation_name"] == (
        "respiratory_distress"
    )
    assert result["observations"][0]["status"] == "YES"


def test_duplicate_observations_are_rejected():
    observations = [
        {"observation_name": "fever", "status": "YES"},
        {"observation_name": " FEVER ", "status": "NO"},
    ]

    result = validate_clinical_observations(observations)

    assert result["is_valid"] is False
    assert any("Duplicate observation" in error for error in result["errors"])


def test_invalid_observation_status_is_rejected():
    observations = [
        {"observation_name": "fever", "status": "MAYBE"}
    ]

    result = validate_clinical_observations(observations)

    assert result["is_valid"] is False


def test_invalid_timestamp_is_rejected():
    observations = [
        {
            "observation_name": "fever",
            "status": "YES",
            "recorded_at": "not-a-date",
        }
    ]

    result = validate_clinical_observations(observations)

    assert result["is_valid"] is False


def test_valid_observations_do_not_assign_urgency():
    observations = [
        {"observation_name": "fever", "status": "YES"}
    ]

    result = evaluate_adult_iitt_rules(observations)

    assert result["evaluation_status"] == "awaiting_clinical_approval"
    assert result["category"] is None
    assert result["urgency_level"] is None
    assert result["requires_clinician_review"] is True


def test_invalid_observations_return_incomplete():
    observations = [
        {"observation_name": "fever", "status": "INVALID"}
    ]

    result = evaluate_adult_iitt_rules(observations)

    assert result["evaluation_status"] == "incomplete"
    assert result["category"] is None
    assert result["urgency_level"] is None
    assert result["requires_clinician_review"] is True

