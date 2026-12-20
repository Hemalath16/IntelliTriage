
import pytest

from services.triage_engine_service import (
    validate_engine_input,
    validate_engine_output,
    run_triage_engine,
)


@pytest.fixture
def patient():
    return {
        "age": 26,
        "gender": "Other",
        "pregnancy_status": "NOT_APPLICABLE",
    }


@pytest.fixture
def symptoms():
    return [
        {
            "symptom_name": "fever",
            "duration": "3 days",
        }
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
    result = validate_engine_input(
        patient,
        symptoms,
        vital_signs,
    )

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
    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
    )

    assert result["evaluation_status"] == "awaiting_clinical_rules"
    assert result["urgency_level"] is None
    assert result["requires_clinician_review"] is True


def test_positive_red_related_observation_does_not_assign_urgency(
    patient,
    symptoms,
    vital_signs,
):
    observations = [
        {
            "observation_name": "respiratory_distress",
            "status": "YES",
        }
    ]

    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        observations,
    )

    assert result["evaluation_status"] == "awaiting_clinical_approval"
    assert result["urgency_level"] is None
    assert result["possible_conditions"] == []
    assert result["red_flags"] == []
    assert result["requires_clinician_review"] is True


def test_engine_preserves_confirmed_red_candidate_when_required_vital_is_missing(
    patient, symptoms, vital_signs
):
    incomplete_vitals = dict(vital_signs)
    incomplete_vitals.pop("heart_rate")
    result = run_triage_engine(
        patient,
        symptoms,
        incomplete_vitals,
        [{"observation_name": "stridor", "status": "YES"}],
    )
    assert result["evaluation_status"] == "incomplete"
    assert result["provisional_triage"]["category"] == "RED"
    assert result["provisional_triage"]["classification_status"] == "PROVISIONAL"
    assert result["provisional_triage"]["classification_enabled"] is False


@pytest.mark.parametrize("rule_id,observation_name", [
    ("REF-RED-TRAUMA-001", "fall_from_twice_height"),
    ("REF-RED-BURNS-001", "suspected_inhalation_injury"),
    ("REF-RED-LIMB-001", "limb_pulseless"),
    ("REF-RED-RESP-001", "breathing_very_fast"),
    ("REF-RED-EXPOSURE-001", "exposure_considered_high_risk_by_clinician"),
])
def test_engine_preserves_reference_card_red_candidate_when_context_is_incomplete(
    patient, symptoms, vital_signs, rule_id, observation_name
):
    incomplete_vitals = dict(vital_signs)
    incomplete_vitals.pop("heart_rate")
    result = run_triage_engine(
        patient,
        symptoms,
        incomplete_vitals,
        [{"observation_name": observation_name, "status": "YES"}],
    )
    assert result["evaluation_status"] == "incomplete"
    assert result["provisional_triage"]["category"] == "RED"
    assert rule_id in result["provisional_triage"]["matched_rule_ids"]


def test_engine_passes_complete_context_to_rules_service(
    patient,
    symptoms,
    vital_signs,
    monkeypatch,
):
    captured = {}

    def fake_evaluate(
        clinical_observations,
        *,
        patient,
        symptoms,
        vital_signs,
    ):
        captured["clinical_observations"] = clinical_observations
        captured["patient"] = patient
        captured["symptoms"] = symptoms
        captured["vital_signs"] = vital_signs

        return {
            "evaluation_status": "awaiting_clinical_approval",
            "ruleset_version": "test-draft-version",
            "observations": clinical_observations,
            "candidate_matches": [],
            "high_risk_vital_signs": [],
            "unassessed_observations": [],
            "unresolved_criteria": [],
            "unresolved_context": [],
            "low_acuity_eligibility": "NOT_ESTABLISHED",
            "validation_errors": [],
            "missing_information": [],
            "reason": "Test context received.",
        }

    monkeypatch.setattr(
        "services.triage_engine_service.evaluate_adult_iitt_rules",
        fake_evaluate,
    )

    observations = [
        {
            "observation_name": "stridor",
            "status": "NO",
        }
    ]

    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        observations,
    )

    assert captured["patient"] is patient
    assert captured["symptoms"] is symptoms
    assert captured["vital_signs"] is vital_signs
    assert captured["clinical_observations"] is observations

    assert result["evaluation_status"] == "awaiting_clinical_approval"
    assert result["urgency_level"] is None
    assert result["requires_clinician_review"] is True


def test_engine_returns_draft_rule_matches_without_final_classification(
    patient,
    symptoms,
    vital_signs,
):
    observations = [
        {
            "observation_name": "stridor",
            "status": "YES",
        }
    ]

    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        observations,
    )

    review = result["clinical_rule_review"]

    assert review["mode"] == "draft_shadow_only"
    assert review["classification_enabled"] is False
    assert review["clinical_approval_status"] == "PENDING"

    assert any(
        item["rule_id"] == "RED-AB-001"
        for item in review["candidate_matches"]
    )

    assert result["urgency_level"] is None
    assert result["red_flags"] == []
