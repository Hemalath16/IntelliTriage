
import pytest

from services.triage_engine_service import (
    validate_engine_input,
    validate_engine_output,
    run_triage_engine,
)


@pytest.fixture
def patient():
    return {"age": 26, "gender": "Other"}


@pytest.fixture
def symptoms():
    return [
        {"symptom_name": "fever", "duration": "3 days"}
    ]


@pytest.fixture
def vital_signs():
    return {
        "temperature": 36.8,
        "heart_rate": 78,
        "respiratory_rate": 18,
        "systolic_bp": 120,
        "diastolic_bp": 80,
        "oxygen_saturation": 98,
        "avpu": "A",
    }


def test_engine_input_validation(patient, symptoms, vital_signs):
    result = validate_engine_input(patient, symptoms, vital_signs)

    assert result["is_valid"] is True


def test_incomplete_output_rejection():
    incomplete_output = {
        "evaluation_status": "awaiting_clinical_rules",
        "urgency_level": None,
        "possible_conditions": [],
        "red_flags": [],
        "missing_information": [],
        "explanation": {
            "summary": "Classification pending.",
            "clinical_rule_explanation": "No approved engine connected.",
        },
    }

    result = validate_engine_output(incomplete_output)

    assert result["is_valid"] is False


def test_valid_output_structure():
    sample_output = {
        "evaluation_status": "completed",
        "urgency_level": "Routine",
        "red_flags": [],
        "possible_conditions": [],
        "missing_information": [],
        "explanation": {
            "summary": "Illustrative structure test only.",
            "clinical_rule_explanation": "Illustrative explanation only.",
        },
    }

    result = validate_engine_output(sample_output)

    assert result["is_valid"] is True


def test_engine_execution(patient, symptoms, vital_signs):
    result = run_triage_engine(patient, symptoms, vital_signs)

    assert result["evaluation_status"] == "awaiting_clinical_rules"
    assert result["urgency_level"] is None
