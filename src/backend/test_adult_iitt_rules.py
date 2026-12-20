
from services.adult_iitt_rules_service import (
    evaluate_adult_iitt_rules,
    validate_clinical_observations,
    RED_OBSERVATION_RULES,
    YELLOW_OBSERVATION_RULES,
    PREGNANCY_RED_RULES,
)
import pytest


def valid_context():
    return {
        "patient": {
            "age": 30,
            "pregnancy_status": "NOT_APPLICABLE",
        },
        "symptoms": [
            {"symptom_name": "Fever"}
        ],
        "vital_signs": {
            "heart_rate": 90,
            "respiratory_rate": 18,
            "temperature": 37,
            "oxygen_saturation": 98,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "avpu": "A",
        },
    }


def evaluate_with_context(observations, context=None):
    context = context or valid_context()

    return evaluate_adult_iitt_rules(
        observations,
        patient=context["patient"],
        symptoms=context["symptoms"],
        vital_signs=context["vital_signs"],
    )


def test_valid_observation_is_normalized():
    result = validate_clinical_observations([
        {
            "observation_name": " Respiratory_Distress ",
            "status": " yes ",
            "value": None,
            "unit": None,
            "notes": "Observed",
            "recorded_at": None,
        }
    ])

    assert result["is_valid"] is True
    assert result["observations"][0]["observation_name"] == (
        "respiratory_distress"
    )
    assert result["observations"][0]["status"] == "YES"


def test_duplicate_observations_are_rejected():
    result = validate_clinical_observations([
        {"observation_name": "fever", "status": "YES"},
        {"observation_name": " FEVER ", "status": "NO"},
    ])

    assert result["is_valid"] is False
    assert any("Duplicate observation" in error for error in result["errors"])


def test_invalid_observation_status_is_rejected():
    result = validate_clinical_observations([
        {"observation_name": "fever", "status": "MAYBE"}
    ])

    assert result["is_valid"] is False


def test_invalid_timestamp_is_rejected():
    result = validate_clinical_observations([
        {
            "observation_name": "fever",
            "status": "YES",
            "recorded_at": "not-a-date",
        }
    ])

    assert result["is_valid"] is False


def test_date_only_timestamp_is_rejected():
    result = validate_clinical_observations([
        {
            "observation_name": "fever",
            "status": "YES",
            "recorded_at": "2026-12-07",
        }
    ])

    assert result["is_valid"] is False


def test_timestamp_without_timezone_is_rejected():
    result = validate_clinical_observations([
        {
            "observation_name": "fever",
            "status": "YES",
            "recorded_at": "2026-12-07T15:30:00",
        }
    ])

    assert result["is_valid"] is False


def test_timezone_aware_timestamp_is_accepted():
    result = validate_clinical_observations([
        {
            "observation_name": "fever",
            "status": "YES",
            "recorded_at": "2026-12-07T15:30:00+05:30",
        }
    ])

    assert result["is_valid"] is True


def test_valid_observations_do_not_assign_urgency():
    result = evaluate_adult_iitt_rules([
        {"observation_name": "fever", "status": "YES"}
    ])

    assert result["evaluation_status"] == "awaiting_clinical_approval"
    assert result["category"] is None
    assert result["urgency_level"] is None
    assert result["classification_enabled"] is False


def test_invalid_observations_return_incomplete():
    result = evaluate_adult_iitt_rules([
        {"observation_name": "fever", "status": "INVALID"}
    ])

    assert result["evaluation_status"] == "incomplete"
    assert result["category"] is None
    assert result["urgency_level"] is None


def test_complete_assessment_context_is_received():
    result = evaluate_with_context([
        {"observation_name": "respiratory_distress", "status": "NO"}
    ])

    assert result["evaluation_status"] == "awaiting_clinical_approval"
    assert result["assessment_context_received"] is True
    assert result["category"] is None
    assert result["urgency_level"] is None


def test_partial_assessment_context_is_rejected():
    result = evaluate_adult_iitt_rules(
        [{"observation_name": "fever", "status": "YES"}],
        patient={"age": 30},
    )

    assert result["evaluation_status"] == "incomplete"
    assert result["category"] is None
    assert result["urgency_level"] is None


def test_incomplete_full_assessment_context_is_rejected():
    context = valid_context()
    del context["vital_signs"]["heart_rate"]

    result = evaluate_with_context(
        [{"observation_name": "fever", "status": "YES"}],
        context,
    )

    assert result["evaluation_status"] == "incomplete"
    assert "heart_rate" in result["missing_information"]
    assert result["urgency_level"] is None


def test_unknown_pregnancy_status_is_preserved():
    context = valid_context()
    context["patient"]["pregnancy_status"] = "UNKNOWN"

    result = evaluate_with_context(
        [{"observation_name": "fever", "status": "YES"}],
        context,
    )

    assert "pregnancy_status_unknown" in result["unresolved_context"]


def test_stridor_produces_red_candidate_match():
    result = evaluate_with_context([
        {"observation_name": "stridor", "status": "YES"}
    ])

    assert any(
        item["rule_id"] == "RED-AB-001"
        for item in result["candidate_matches"]
    )

    assert result["category"] is None
    assert result["urgency_level"] is None


def test_one_combined_disability_finding_does_not_match():
    result = evaluate_with_context([
        {"observation_name": "headache", "status": "YES"}
    ])

    assert not any(
        item["rule_id"] == "RED-DIS-002"
        for item in result["candidate_matches"]
    )


def test_two_combined_disability_findings_match():
    result = evaluate_with_context([
        {"observation_name": "headache", "status": "YES"},
        {"observation_name": "stiff_neck", "status": "YES"},
    ])

    assert any(
        item["rule_id"] == "RED-DIS-002"
        for item in result["candidate_matches"]
    )


def test_hypoglycaemia_is_a_separate_red_candidate():
    result = evaluate_with_context([
        {"observation_name": "hypoglycaemia", "status": "YES"}
    ])

    assert any(
        item["rule_id"] == "RED-DIS-003"
        for item in result["candidate_matches"]
    )


def test_yellow_candidate_is_detected_when_no_red_matches():
    result = evaluate_with_context([
        {"observation_name": "wheezing", "status": "YES"}
    ])

    assert any(
        item["rule_id"] == "YELLOW-AB-002"
        for item in result["candidate_matches"]
    )


def test_red_candidate_prevents_yellow_step_evaluation():
    result = evaluate_with_context([
        {"observation_name": "stridor", "status": "YES"},
        {"observation_name": "wheezing", "status": "YES"},
    ])

    assert any(
        item["source_category"] == "RED"
        for item in result["candidate_matches"]
    )

    assert not any(
        item["source_category"] == "YELLOW"
        for item in result["candidate_matches"]
    )


def test_high_risk_heart_rate_does_not_assign_red_category():
    context = valid_context()
    context["vital_signs"]["heart_rate"] = 55

    result = evaluate_with_context([], context)

    assert result["candidate_matches"] == []
    assert any(
        item["vital_sign"] == "heart_rate"
        for item in result["high_risk_vital_signs"]
    )
    assert result["category"] is None
    assert result["urgency_level"] is None


def test_high_risk_oxygen_saturation_is_detected():
    context = valid_context()
    context["vital_signs"]["oxygen_saturation"] = 91

    result = evaluate_with_context([], context)

    assert any(
        item["vital_sign"] == "oxygen_saturation"
        for item in result["high_risk_vital_signs"]
    )


def test_all_documented_high_risk_vitals_are_review_findings_not_direct_categories():
    cases = [
        ("heart_rate", 55, "HRV-HEART_RATE"),
        ("heart_rate", 131, "HRV-HEART_RATE"),
        ("respiratory_rate", 9, "HRV-RESPIRATORY_RATE"),
        ("respiratory_rate", 31, "HRV-RESPIRATORY_RATE"),
        ("temperature", 35.9, "HRV-TEMPERATURE"),
        ("temperature", 39.1, "HRV-TEMPERATURE"),
        ("oxygen_saturation", 91, "HRV-OXYGEN_SATURATION"),
        ("avpu", "V", "HRV-AVPU"),
    ]
    for field, value, rule_id in cases:
        context = valid_context()
        context["vital_signs"][field] = value
        result = evaluate_with_context([], context)
        assert any(item["rule_id"] == rule_id for item in result["high_risk_vital_signs"])
        assert result["candidate_matches"] == []
        assert result["category"] is None


def test_red_heart_rate_cutoffs_remain_separate_from_high_risk_cutoffs():
    for heart_rate in (49, 151):
        context = valid_context()
        context["vital_signs"]["heart_rate"] = heart_rate
        result = evaluate_with_context([], context)
        assert any(item["rule_id"] == "RED-CIR-004" for item in result["candidate_matches"])



def test_unknown_observation_is_not_treated_as_positive():
    result = evaluate_with_context([
        {"observation_name": "stridor", "status": "UNKNOWN"}
    ])

    assert result["candidate_matches"] == []
    assert "stridor" in result["unassessed_observations"]


def test_not_assessed_observation_is_not_treated_as_negative():
    result = evaluate_with_context([
        {"observation_name": "stridor", "status": "NOT_ASSESSED"}
    ])

    assert result["candidate_matches"] == []
    assert "stridor" in result["unassessed_observations"]


def test_pregnancy_red_rule_requires_pregnant_status():
    context = valid_context()
    context["patient"]["pregnancy_status"] = "UNKNOWN"

    result = evaluate_with_context([
        {
            "observation_name": "pregnancy_severe_headache",
            "status": "YES",
        }
    ], context)

    assert not any(
        item["rule_id"] == "RED-PREG-004"
        for item in result["candidate_matches"]
    )

    assert "pregnancy_status_unknown" in result["unresolved_context"]


def test_pregnancy_red_candidate_is_detected_when_status_is_pregnant():
    context = valid_context()
    context["patient"]["pregnancy_status"] = "PREGNANT"

    # valid_context now supplies both required BP values.
    result = evaluate_with_context([
        {
            "observation_name": "pregnancy_severe_headache",
            "status": "YES",
        }
    ], context)

    assert result["evaluation_status"] == "awaiting_clinical_approval"
    assert any(
        item["rule_id"] == "RED-PREG-004"
        for item in result["candidate_matches"]
    )


def test_capillary_refill_greater_than_three_is_candidate_red():
    result = evaluate_with_context([
        {
            "observation_name": "capillary_refill_time",
            "status": "YES",
            "value": 4,
            "unit": "seconds",
        }
    ])

    assert any(
        item["rule_id"] == "RED-CIR-003"
        for item in result["candidate_matches"]
    )


def test_capillary_refill_status_conflict_is_reported():
    result = evaluate_with_context([
        {
            "observation_name": "capillary_refill_time",
            "status": "NO",
            "value": 4,
            "unit": "seconds",
        }
    ])

    assert any(
        item["rule_id"] == "RED-CIR-003"
        for item in result["candidate_matches"]
    )

    assert (
        "capillary_refill_status_conflicts_with_measurement"
        in result["unresolved_criteria"]
    )


def test_no_matches_do_not_establish_green():
    result = evaluate_with_context([])

    assert result["candidate_matches"] == []
    assert result["high_risk_vital_signs"] == []
    assert result["category"] is None
    assert result["urgency_level"] is None
    assert result["low_acuity_eligibility"] == "NOT_ESTABLISHED"


def test_draft_rules_are_never_approved_for_automated_use():
    result = evaluate_with_context([
        {"observation_name": "stridor", "status": "YES"}
    ])

    assert result["classification_enabled"] is False

    for item in result["candidate_matches"]:
        assert item["approved_for_automated_use"] is False


@pytest.mark.parametrize("observation_name,rule", RED_OBSERVATION_RULES.items())
def test_each_direct_red_mapping_positive_negative_unknown_not_assessed_and_missing(
    observation_name, rule
):
    positive = evaluate_with_context([{"observation_name": observation_name, "status": "YES"}])
    assert rule[0] in {item["rule_id"] for item in positive["candidate_matches"]}

    for status in ("NO", "UNKNOWN", "NOT_ASSESSED"):
        result = evaluate_with_context([{"observation_name": observation_name, "status": status}])
        assert rule[0] not in {item["rule_id"] for item in result["candidate_matches"]}
        if status in {"UNKNOWN", "NOT_ASSESSED"}:
            assert observation_name in result["unassessed_observations"]

    missing = evaluate_with_context([])
    assert rule[0] not in {item["rule_id"] for item in missing["candidate_matches"]}
    incomplete_context = evaluate_adult_iitt_rules(
        [{"observation_name": observation_name, "status": "YES"}],
        patient={"age": 30},
    )
    assert rule[0] in {item["rule_id"] for item in incomplete_context["candidate_matches"]}


@pytest.mark.parametrize("observation_name,rule", YELLOW_OBSERVATION_RULES.items())
def test_each_yellow_mapping_positive_negative_unknown_not_assessed_and_missing(
    observation_name, rule
):
    context = valid_context()
    if observation_name == "pregnancy_referred_for_complications":
        context["patient"]["pregnancy_status"] = "PREGNANT"
    positive = evaluate_with_context(
        [{"observation_name": observation_name, "status": "YES"}], context
    )
    assert rule[0] in {item["rule_id"] for item in positive["candidate_matches"]}

    for status in ("NO", "UNKNOWN", "NOT_ASSESSED"):
        result = evaluate_with_context(
            [{"observation_name": observation_name, "status": status}], context
        )
        assert rule[0] not in {item["rule_id"] for item in result["candidate_matches"]}
        if status in {"UNKNOWN", "NOT_ASSESSED"}:
            assert observation_name in result["unassessed_observations"]

    missing = evaluate_with_context([], context)
    assert rule[0] not in {item["rule_id"] for item in missing["candidate_matches"]}
    incomplete_context = evaluate_adult_iitt_rules(
        [{"observation_name": observation_name, "status": "YES"}],
        patient={"age": 30, "pregnancy_status": "PREGNANT"},
    )
    assert rule[0] in {item["rule_id"] for item in incomplete_context["candidate_matches"]}


def test_pregnancy_yellow_candidate_is_not_applied_to_nonpregnant_patient():
    result = evaluate_with_context([
        {"observation_name": "pregnancy_referred_for_complications", "status": "YES"}
    ])
    assert "YELLOW-OTH-011" not in {item["rule_id"] for item in result["candidate_matches"]}


@pytest.mark.parametrize("observation_name,rule", PREGNANCY_RED_RULES.items())
def test_each_pregnancy_red_rule_requires_pregnant_context_and_handles_statuses(
    observation_name, rule
):
    context = valid_context()
    context["patient"]["pregnancy_status"] = "PREGNANT"
    positive = evaluate_with_context(
        [{"observation_name": observation_name, "status": "YES"}], context
    )
    assert rule[0] in {item["rule_id"] for item in positive["candidate_matches"]}

    for status in ("NO", "UNKNOWN", "NOT_ASSESSED"):
        result = evaluate_with_context(
            [{"observation_name": observation_name, "status": status}], context
        )
        assert rule[0] not in {item["rule_id"] for item in result["candidate_matches"]}

    nonpregnant = evaluate_with_context(
        [{"observation_name": observation_name, "status": "YES"}], valid_context()
    )
    assert rule[0] not in {item["rule_id"] for item in nonpregnant["candidate_matches"]}
    incomplete_context = evaluate_adult_iitt_rules(
        [{"observation_name": observation_name, "status": "YES"}],
        patient={"age": 30, "pregnancy_status": "PREGNANT"},
    )
    assert rule[0] in {item["rule_id"] for item in incomplete_context["candidate_matches"]}


@pytest.mark.parametrize("age,expected", [(50, False), (51, True), (72, True)])
@pytest.mark.parametrize("observation_name,rule_id", [
    ("acute_chest_pain", "RED-OTH-005A"),
    ("acute_abdominal_pain", "RED-OTH-005B"),
])
def test_over_50_pain_red_rules_use_strict_age_boundary(age, expected, observation_name, rule_id):
    context = valid_context()
    context["patient"]["age"] = age
    result = evaluate_with_context([
        {"observation_name": observation_name, "status": "YES"}
    ], context)
    assert (rule_id in {item["rule_id"] for item in result["candidate_matches"]}) is expected


@pytest.mark.parametrize("status,expected", [
    ("YES", True), ("NO", False), ("UNKNOWN", False),
    ("NOT_ASSESSED", False),
])
@pytest.mark.parametrize("observation_name,rule_id", [
    ("acute_chest_pain", "RED-OTH-005A"),
    ("acute_abdominal_pain", "RED-OTH-005B"),
])
def test_over_50_conditional_red_observation_statuses(status, expected, observation_name, rule_id):
    context = valid_context()
    context["patient"]["age"] = 51
    result = evaluate_with_context([
        {"observation_name": observation_name, "status": status}
    ], context)
    assert (rule_id in {item["rule_id"] for item in result["candidate_matches"]}) is expected


@pytest.mark.parametrize("heart_rate,red,high_risk", [
    (49, True, False), (50, False, True), (59, False, True),
    (60, False, False), (130, False, False), (131, False, True),
    (150, False, True), (151, True, False),
])
def test_red_and_high_risk_heart_rate_boundaries_are_distinct(heart_rate, red, high_risk):
    context = valid_context()
    context["vital_signs"]["heart_rate"] = heart_rate
    result = evaluate_with_context([], context)
    assert ("RED-CIR-004" in {item["rule_id"] for item in result["candidate_matches"]}) is red
    assert any(item["vital_sign"] == "heart_rate" for item in result["high_risk_vital_signs"]) is high_risk


@pytest.mark.parametrize("field,value,expected", [
    ("systolic_bp", 159, False), ("systolic_bp", 160, True),
    ("diastolic_bp", 109, False), ("diastolic_bp", 110, True),
])
def test_pregnancy_red_blood_pressure_thresholds(field, value, expected):
    context = valid_context()
    context["patient"]["pregnancy_status"] = "PREGNANT"
    context["vital_signs"][field] = value
    result = evaluate_with_context([], context)
    ids = {item["rule_id"] for item in result["candidate_matches"]}
    target = "RED-PREG-008" if field == "systolic_bp" else "RED-PREG-009"
    assert (target in ids) is expected


@pytest.mark.parametrize("status,value,expected", [
    ("YES", 3, False), ("YES", 3.1, True), ("NO", 4, True),
    ("UNKNOWN", None, False), ("NOT_ASSESSED", None, False),
])
def test_capillary_refill_status_and_value_matrix(status, value, expected):
    observation = {"observation_name": "capillary_refill_time", "status": status}
    if value is not None:
        observation.update({"value": value, "unit": "seconds"})
    result = evaluate_with_context([observation])
    ids = {item["rule_id"] for item in result["candidate_matches"]}
    assert ("RED-CIR-003" in ids) is expected


def test_positive_red_survives_missing_assessment_context():
    result = evaluate_adult_iitt_rules(
        [{"observation_name": "stridor", "status": "YES"}],
        patient={"age": 30},
    )
    assert result["evaluation_status"] == "incomplete"
    assert "RED-AB-001" in {item["rule_id"] for item in result["candidate_matches"]}


def test_measurement_red_precedes_yellow_when_other_vital_is_missing():
    context = valid_context()
    context["vital_signs"]["heart_rate"] = 49
    del context["vital_signs"]["temperature"]
    result = evaluate_with_context([
        {"observation_name": "wheezing", "status": "YES"}
    ], context)
    ids = {item["rule_id"] for item in result["candidate_matches"]}
    assert result["evaluation_status"] == "incomplete"
    assert "RED-CIR-004" in ids
    assert "YELLOW-AB-002" not in ids
