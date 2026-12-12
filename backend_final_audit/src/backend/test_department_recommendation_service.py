from services.department_recommendation_service import (
    recommend_department,
    validate_department_mapping,
)


def test_missing_presentation_returns_incomplete():
    result = recommend_department("")

    assert result["recommendation_status"] == "incomplete"
    assert result["department"] is None
    assert result["speciality"] is None
    assert result["requires_clinician_review"] is True


def test_missing_mapping_awaits_clinical_approval():
    result = recommend_department("fever")

    assert result["recommendation_status"] == "awaiting_clinical_approval"
    assert result["department"] is None
    assert result["speciality"] is None
    assert result["requires_clinician_review"] is True


def test_invalid_mapping_is_rejected():
    result = recommend_department(
        "fever",
        approved_mapping={"fever": {"department": "Emergency"}}
    )

    assert result["recommendation_status"] == "invalid_mapping"
    assert result["department"] is None
    assert result["speciality"] is None
    assert result["requires_clinician_review"] is True


def test_unmatched_presentation_returns_no_approved_mapping():
    mapping = {
        "chest pain": {
            "department": "Test Department",
            "speciality": "Test Speciality",
        }
    }

    result = recommend_department(
        "fever",
        approved_mapping=mapping
    )

    assert result["recommendation_status"] == "no_approved_mapping"
    assert result["department"] is None
    assert result["speciality"] is None


def test_valid_supplied_mapping_returns_recommendation():
    # Test-only mapping. This is not a clinically approved rule.
    mapping = {
        " FEVER ": {
            "department": "Test Department",
            "speciality": "Test Speciality",
        }
    }

    result = recommend_department(
        " Fever ",
        approved_mapping=mapping
    )

    assert result["recommendation_status"] == "recommended"
    assert result["department"] == "Test Department"
    assert result["speciality"] == "Test Speciality"
    assert result["requires_clinician_review"] is True


def test_mapping_without_required_fields_is_invalid():
    result = validate_department_mapping({
        "fever": {
            "department": "",
            "speciality": None,
        }
    })

    assert result["is_valid"] is False
    assert len(result["errors"]) == 2