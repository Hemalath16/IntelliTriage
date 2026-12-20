from services.adult_iitt_reference_card_service import (
    evaluate_adult_iitt_reference_card,
)
import pytest


def evaluate(observations, age=35):
    return evaluate_adult_iitt_reference_card(
        observations,
        patient={"age": age},
    )


def has_rule(result, rule_id):
    return any(
        item["rule_id"] == rule_id
        for item in result["candidate_matches"]
    )


def test_fall_from_twice_height_creates_trauma_candidate():
    result = evaluate([
        {
            "observation_name": "fall_from_twice_height",
            "status": "YES",
        }
    ])

    assert has_rule(result, "REF-RED-TRAUMA-001")


def test_high_speed_crash_creates_trauma_candidate():
    result = evaluate([
        {
            "observation_name": "high_speed_motor_vehicle_crash",
            "status": "YES",
        }
    ])

    assert has_rule(result, "REF-RED-TRAUMA-001")


def test_penetrating_trauma_requires_exception_review():
    result = evaluate([
        {
            "observation_name": "penetrating_trauma",
            "status": "YES",
        }
    ])

    assert has_rule(result, "REF-RED-TRAUMA-001")

    assert (
        "penetrating_trauma_distal_injury_exception_not_structured"
        in result["unresolved_criteria"]
    )


def test_multiple_trauma_findings_produce_one_group_candidate():
    result = evaluate([
        {
            "observation_name": "crush_injury",
            "status": "YES",
        },
        {
            "observation_name": "polytrauma",
            "status": "YES",
        },
        {
            "observation_name": "anticoagulant_use",
            "status": "YES",
        },
    ])

    trauma_candidates = [
        item
        for item in result["candidate_matches"]
        if item["rule_id"] == "REF-RED-TRAUMA-001"
    ]

    assert len(trauma_candidates) == 1
    assert len(trauma_candidates[0]["evidence"]) == 3


def test_major_burn_over_15_percent_creates_candidate():
    result = evaluate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "partial_thickness",
        },
        {
            "observation_name": "burn_body_surface_area_percent",
            "status": "YES",
            "value": 16,
            "unit": "%",
        },
    ])

    assert has_rule(result, "REF-RED-BURNS-001")


def test_burn_at_exactly_15_percent_does_not_match_bsa_criterion():
    result = evaluate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "partial_thickness",
        },
        {
            "observation_name": "burn_body_surface_area_percent",
            "status": "YES",
            "value": 15,
            "unit": "%",
        },
    ])

    assert not has_rule(result, "REF-RED-BURNS-001")


def test_inhalation_injury_creates_burn_candidate():
    result = evaluate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "full_thickness",
        },
        {
            "observation_name": "suspected_inhalation_injury",
            "status": "YES",
        },
    ])

    assert has_rule(result, "REF-RED-BURNS-001")


def test_circumferential_burn_creates_candidate():
    result = evaluate([
        {
            "observation_name": "burn_depth",
            "status": "YES",
            "value": "full_thickness",
        },
        {
            "observation_name": "circumferential_burn",
            "status": "YES",
        },
    ])

    assert has_rule(result, "REF-RED-BURNS-001")


def test_burn_in_patient_over_70_creates_candidate():
    result = evaluate(
        [
            {
                "observation_name": "other_trauma_or_burns",
                "status": "YES",
            },
            {
                "observation_name": "burn_depth",
                "status": "YES",
                "value": "partial_thickness",
            },
        ],
        age=71,
    )

    assert has_rule(result, "REF-RED-BURNS-001")


def test_burn_candidate_requires_depth_review():
    result = evaluate([
        {
            "observation_name": "burn_body_surface_area_percent",
            "status": "YES",
            "value": 20,
            "unit": "%",
        }
    ])

    assert has_rule(result, "REF-RED-BURNS-001")

    assert (
        "major_burn_depth_requires_partial_or_full_thickness_confirmation"
        in result["unresolved_criteria"]
    )


def test_pulseless_limb_creates_candidate():
    result = evaluate([
        {
            "observation_name": "limb_pulseless",
            "status": "YES",
        }
    ])

    assert has_rule(result, "REF-RED-LIMB-001")


def test_painful_pale_limb_creates_candidate():
    result = evaluate([
        {
            "observation_name": "limb_pain",
            "status": "YES",
        },
        {
            "observation_name": "limb_pale",
            "status": "YES",
        },
    ])

    assert has_rule(result, "REF-RED-LIMB-001")


def test_painful_limb_with_numbness_creates_candidate():
    result = evaluate([
        {
            "observation_name": "limb_pain",
            "status": "YES",
        },
        {
            "observation_name": "limb_numb",
            "status": "YES",
        },
    ])

    assert has_rule(result, "REF-RED-LIMB-001")


def test_painful_limb_with_unknown_associated_findings_is_unresolved():
    result = evaluate([
        {
            "observation_name": "limb_pain",
            "status": "YES",
        },
        {
            "observation_name": "limb_pale",
            "status": "UNKNOWN",
        },
    ])

    assert not has_rule(result, "REF-RED-LIMB-001")

    assert (
        "threatened_limb_associated_findings_incomplete"
        in result["unresolved_criteria"]
    )


def test_respiratory_distress_detail_creates_candidate():
    result = evaluate([
        {
            "observation_name": "accessory_muscle_use_neck",
            "status": "YES",
        }
    ])

    assert has_rule(result, "REF-RED-RESP-001")


def test_respiratory_parent_conflict_is_reported():
    result = evaluate([
        {
            "observation_name": "respiratory_distress",
            "status": "NO",
        },
        {
            "observation_name": "unable_to_talk_unaided",
            "status": "YES",
        },
    ])

    assert has_rule(result, "REF-RED-RESP-001")

    assert (
        "respiratory_distress_parent_conflicts_with_positive_sign"
        in result["unresolved_criteria"]
    )


def test_high_risk_ingestion_requires_clinician_recorded_assessment():
    result = evaluate([
        {
            "observation_name": "exposure_considered_high_risk_by_clinician",
            "status": "YES",
        },
        {
            "observation_name": "suspected_substance",
            "status": "YES",
            "value": "Recorded substance",
        },
    ])

    assert has_rule(result, "REF-RED-EXPOSURE-001")


def test_substance_name_alone_does_not_create_candidate():
    result = evaluate([
        {
            "observation_name": "suspected_substance",
            "status": "YES",
            "value": "Recorded substance",
        }
    ])

    assert not has_rule(result, "REF-RED-EXPOSURE-001")

    assert (
        "ingestion_exposure_requires_clinician_risk_assessment"
        in result["unresolved_criteria"]
    )


def test_unknown_observation_is_reported():
    result = evaluate([
        {
            "observation_name": "fall_from_twice_height",
            "status": "YES",
        },
        {
            "observation_name": "unknown_observation_code",
            "status": "YES",
        },
    ])

    assert "unknown_observation_code" in (
        result["unknown_observations"]
    )

    assert has_rule(result, "REF-RED-TRAUMA-001")


def test_reference_card_evaluator_never_assigns_classification():
    result = evaluate([
        {
            "observation_name": "fall_from_twice_height",
            "status": "YES",
        }
    ])

    assert result["classification_enabled"] is False
    assert result["clinical_approval_status"] == "PENDING"

    for item in result["candidate_matches"]:
        assert item["approved_for_automated_use"] is False


@pytest.mark.parametrize("rule_id,observation_name", [
    ("REF-RED-TRAUMA-001", "fall_from_twice_height"),
    ("REF-RED-BURNS-001", "suspected_inhalation_injury"),
    ("REF-RED-LIMB-001", "limb_pulseless"),
    ("REF-RED-RESP-001", "breathing_very_fast"),
    ("REF-RED-EXPOSURE-001", "exposure_considered_high_risk_by_clinician"),
])
def test_each_reference_card_red_group_handles_positive_negative_unknown_not_assessed_and_missing(
    rule_id, observation_name
):
    positive = evaluate([{"observation_name": observation_name, "status": "YES"}])
    assert has_rule(positive, rule_id)

    for status in ("NO", "UNKNOWN", "NOT_ASSESSED"):
        result = evaluate([{"observation_name": observation_name, "status": status}])
        assert not has_rule(result, rule_id)
        if status in {"UNKNOWN", "NOT_ASSESSED"}:
            assert observation_name in result["unassessed_observations"]

    missing = evaluate([])
    assert not has_rule(missing, rule_id)
