from services.department_mapping_registry_service import (
    validate_department_registry,
    build_approved_department_mapping,
    recommend_department_from_registry,
)


def pending_mapping():
    return {
        "clinical_presentation": "example presentation",
        "department": "Test Department",
        "speciality": "Test Speciality",
        "protocol_version": "test-version",
        "source_reference": "test protocol reference",
        "approval_status": "PENDING",
    }


def approved_mapping():
    return {
        "clinical_presentation": "example presentation",
        "department": "Test Department",
        "speciality": "Test Speciality",
        "protocol_version": "test-version",
        "source_reference": "test protocol reference",
        "approval_status": "APPROVED",
        "clinical_reviewer": "Test Reviewer",
        "clinical_reviewer_role": "Test Supervisor",
        "approval_date": "2026-12-08T10:30:00+05:30",
    }


def test_pending_mapping_is_valid_but_not_exposed():

    result = validate_department_registry([
        pending_mapping()
    ])

    assert result["is_valid"] is True

    registry = build_approved_department_mapping([
        pending_mapping()
    ])

    assert registry["mapping"] == {}
    assert registry["approved_mapping_count"] == 0


def test_approved_mapping_is_exposed():

    result = build_approved_department_mapping([
        approved_mapping()
    ])

    assert result["is_valid"] is True

    assert result["mapping"] == {
        "example presentation": {
            "department": "Test Department",
            "speciality": "Test Speciality",
        }
    }


def test_rejected_mapping_is_not_exposed():

    entry = pending_mapping()
    entry["approval_status"] = "REJECTED"

    result = build_approved_department_mapping([entry])

    assert result["mapping"] == {}


def test_missing_clinical_presentation_is_rejected():

    entry = approved_mapping()
    entry["clinical_presentation"] = " "

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_missing_department_is_rejected():

    entry = approved_mapping()
    entry["department"] = ""

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_missing_speciality_is_rejected():

    entry = approved_mapping()
    entry["speciality"] = None

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_missing_source_reference_is_rejected():

    entry = approved_mapping()
    entry["source_reference"] = ""

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_missing_protocol_version_is_rejected():

    entry = approved_mapping()
    entry["protocol_version"] = ""

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_invalid_approval_status_is_rejected():

    entry = pending_mapping()
    entry["approval_status"] = "MAYBE"

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_approved_entry_requires_reviewer():

    entry = approved_mapping()
    entry["clinical_reviewer"] = ""

    result = validate_department_registry([entry])

    assert result["is_valid"] is False
    assert result["mapping"] if "mapping" in result else True


def test_approved_entry_requires_reviewer_role():

    entry = approved_mapping()
    entry["clinical_reviewer_role"] = ""

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_approved_entry_requires_approval_date():

    entry = approved_mapping()
    entry["approval_date"] = ""

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_approved_entry_rejects_invalid_timestamp():

    entry = approved_mapping()
    entry["approval_date"] = "not-a-date"

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_approved_entry_rejects_timestamp_without_timezone():

    entry = approved_mapping()
    entry["approval_date"] = "2026-12-08T10:30:00"

    result = validate_department_registry([entry])

    assert result["is_valid"] is False


def test_duplicate_presentations_are_rejected():

    first = approved_mapping()
    second = approved_mapping()

    second["clinical_presentation"] = (
        "  EXAMPLE   PRESENTATION  "
    )

    result = validate_department_registry([
        first,
        second,
    ])

    assert result["is_valid"] is False

    assert "example presentation" in (
        result["duplicate_presentations"]
    )


def test_duplicate_presentations_are_not_exposed():

    first = approved_mapping()
    second = approved_mapping()

    result = build_approved_department_mapping([
        first,
        second,
    ])

    assert result["mapping"] == {}


def test_empty_registry_does_not_create_mappings():

    result = build_approved_department_mapping([])

    assert result["mapping"] == {}
    assert result["approved_mapping_count"] == 0


def test_non_list_registry_is_rejected():

    result = validate_department_registry(
        approved_mapping()
    )

    assert result["is_valid"] is False


def test_recommendation_without_approved_mapping_stays_pending():

    result = recommend_department_from_registry(
        "example presentation",
        [pending_mapping()],
    )

    assert result["recommendation_status"] == (
        "awaiting_clinical_approval"
    )

    assert result["department"] is None
    assert result["speciality"] is None


def test_recommendation_uses_explicit_approved_test_mapping():

    result = recommend_department_from_registry(
        "example presentation",
        [approved_mapping()],
    )

    assert result["recommendation_status"] == "recommended"
    assert result["department"] == "Test Department"
    assert result["speciality"] == "Test Speciality"
    assert result["requires_clinician_review"] is True