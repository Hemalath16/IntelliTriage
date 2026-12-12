from services.triage_engine_service import run_triage_engine


def valid_patient():
    return {
        "age": 35,
        "gender": "Other",
        "pregnancy_status": "NOT_APPLICABLE",
    }


def valid_symptoms():
    return [
        {
            "symptom_name": "injury",
            "duration": "recent",
        }
    ]


def valid_vitals():
    return {
        "temperature": 37,
        "heart_rate": 90,
        "respiratory_rate": 18,
        "oxygen_saturation": 98,
        "systolic_bp": 120,
        "diastolic_bp": 80,
        "avpu": "A",
    }


def test_reference_card_candidate_reaches_engine_review():

    observations = [
        {
            "observation_name": "fall_from_twice_height",
            "status": "YES",
        }
    ]

    result = run_triage_engine(
        valid_patient(),
        valid_symptoms(),
        valid_vitals(),
        observations,
    )

    review = result["clinical_rule_review"]
    reference_review = review["reference_card_review"]

    assert result["evaluation_status"] == (
        "awaiting_clinical_approval"
    )

    assert any(
        item["rule_id"] == "REF-RED-TRAUMA-001"
        for item in review["candidate_matches"]
    )

    assert reference_review["classification_enabled"] is False
    assert reference_review["clinical_approval_status"] == "PENDING"

    assert result["urgency_level"] is None
    assert result["red_flags"] == []


def test_multiple_reference_card_candidates_remain_draft():

    observations = [
        {
            "observation_name": "limb_pulseless",
            "status": "YES",
        },
        {
            "observation_name": "accessory_muscle_use_neck",
            "status": "YES",
        },
    ]

    result = run_triage_engine(
        valid_patient(),
        valid_symptoms(),
        valid_vitals(),
        observations,
    )

    review = result["clinical_rule_review"]

    rule_ids = {
        item["rule_id"]
        for item in review["candidate_matches"]
    }

    assert "REF-RED-LIMB-001" in rule_ids
    assert "REF-RED-RESP-001" in rule_ids

    assert result["urgency_level"] is None
    assert result["red_flags"] == []
    assert review["classification_enabled"] is False