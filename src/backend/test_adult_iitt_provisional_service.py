from services.adult_iitt_provisional_service import build_provisional_result
from services.adult_iitt_rules_service import (
    RED_OBSERVATION_RULES, YELLOW_OBSERVATION_RULES,
    COMBINED_DISABILITY_OBSERVATIONS,
    PREGNANCY_RED_RULES,
)
import pytest


def baseline():
    names = set(RED_OBSERVATION_RULES) | set(YELLOW_OBSERVATION_RULES) | set(COMBINED_DISABILITY_OBSERVATIONS) | {"capillary_refill_time"}
    observations = [{"observation_name": name, "status": "NO", "value": None, "unit": None, "notes": None, "recorded_at": None} for name in sorted(names)]
    return ({"evaluation_status":"awaiting_clinical_approval", "ruleset_version":"DRAFT-V1", "observations":observations, "candidate_matches":[], "high_risk_vital_signs":[], "unresolved_criteria":[], "unresolved_context":[]}, {"age":30,"pregnancy_status":"NOT_PREGNANT"}, {"heart_rate":80,"respiratory_rate":16,"temperature":37,"oxygen_saturation":98,"avpu":"A"})


def pregnant_baseline():
    draft, patient, vitals = baseline()
    patient["pregnancy_status"] = "PREGNANT"
    draft["observations"].extend({
        "observation_name": name, "status": "NO"
    } for name in PREGNANCY_RED_RULES)
    vitals.update({"systolic_bp": 120, "diastolic_bp": 80})
    return draft, patient, vitals


@pytest.mark.parametrize("observation_name", sorted(
    set(RED_OBSERVATION_RULES)
    | set(COMBINED_DISABILITY_OBSERVATIONS)
    | {"capillary_refill_time"}
))
@pytest.mark.parametrize("status", ["UNKNOWN", "NOT_ASSESSED"])
def test_every_required_red_observation_unknown_or_not_assessed_blocks_green(
    observation_name, status
):
    draft, patient, vitals = baseline()
    next(row for row in draft["observations"] if row["observation_name"] == observation_name)["status"] = status
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert observation_name in result["unresolved_required_criteria"]


@pytest.mark.parametrize("observation_name", sorted(
    set(RED_OBSERVATION_RULES)
    | set(COMBINED_DISABILITY_OBSERVATIONS)
    | {"capillary_refill_time"}
))
def test_every_required_red_observation_missing_blocks_green(observation_name):
    draft, patient, vitals = baseline()
    draft["observations"] = [
        row for row in draft["observations"]
        if row["observation_name"] != observation_name
    ]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert observation_name in result["unresolved_required_criteria"]


@pytest.mark.parametrize("observation_name", sorted(PREGNANCY_RED_RULES))
@pytest.mark.parametrize("status", ["UNKNOWN", "NOT_ASSESSED"])
def test_every_applicable_pregnancy_red_observation_unknown_blocks_green(observation_name, status):
    draft, patient, vitals = pregnant_baseline()
    next(row for row in draft["observations"] if row["observation_name"] == observation_name)["status"] = status
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert observation_name in result["unresolved_required_criteria"]


@pytest.mark.parametrize("observation_name", sorted(PREGNANCY_RED_RULES))
def test_every_applicable_pregnancy_red_observation_missing_blocks_green(observation_name):
    draft, patient, vitals = pregnant_baseline()
    draft["observations"] = [
        row for row in draft["observations"]
        if row["observation_name"] != observation_name
    ]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert observation_name in result["unresolved_required_criteria"]


@pytest.mark.parametrize("observation_name", sorted(YELLOW_OBSERVATION_RULES))
@pytest.mark.parametrize("status", ["UNKNOWN", "NOT_ASSESSED"])
def test_every_applicable_yellow_observation_unknown_blocks_green(observation_name, status):
    draft, patient, vitals = (
        pregnant_baseline()
        if observation_name == "pregnancy_referred_for_complications"
        else baseline()
    )
    next(row for row in draft["observations"] if row["observation_name"] == observation_name)["status"] = status
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert observation_name in result["unresolved_required_criteria"]


@pytest.mark.parametrize("observation_name", sorted(YELLOW_OBSERVATION_RULES))
def test_every_applicable_yellow_observation_missing_blocks_green(observation_name):
    draft, patient, vitals = (
        pregnant_baseline()
        if observation_name == "pregnancy_referred_for_complications"
        else baseline()
    )
    draft["observations"] = [
        row for row in draft["observations"]
        if row["observation_name"] != observation_name
    ]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert observation_name in result["unresolved_required_criteria"]


def test_documented_red_match_is_provisional_and_keeps_final_gate_off():
    draft, patient, vitals = baseline()
    draft["observations"].append({"observation_name":"unresponsive","status":"YES"})
    draft["candidate_matches"]=[{"rule_id":"RED-GEN-001","source_category":"RED","observation_name":"unresponsive","description":"Unresponsive"}]
    result=build_provisional_result(draft,patient,vitals)
    assert result["category"]=="RED"
    assert result["classification_status"]=="PROVISIONAL"
    assert result["classification_enabled"] is False


def test_yellow_requires_red_criteria_assessed_absent():
    draft, patient, vitals=baseline()
    next(row for row in draft["observations"] if row["observation_name"]=="wheezing")["status"]="YES"
    draft["candidate_matches"]=[{"rule_id":"YELLOW-AB-002","source_category":"YELLOW","observation_name":"wheezing","description":"Wheezing"}]
    result=build_provisional_result(draft,patient,vitals)
    assert result["category"]=="YELLOW"
    draft["observations"][0]["status"]="UNKNOWN"
    assert build_provisional_result(draft,patient,vitals)["category"]=="REVIEW_REQUIRED"


def test_green_requires_complete_negative_criteria_and_normal_high_risk_vitals():
    draft, patient, vitals=baseline()
    result=build_provisional_result(draft,patient,vitals)
    assert result["category"]=="GREEN"
    draft["observations"].pop()
    assert build_provisional_result(draft,patient,vitals)["category"]=="REVIEW_REQUIRED"


def test_high_risk_vitals_require_review_and_not_green():
    draft, patient, vitals=baseline()
    draft["high_risk_vital_signs"]=[{"rule_id":"HRV-HR","vital_sign":"heart_rate"}]
    result=build_provisional_result(draft,patient,vitals)
    assert result["category"]=="REVIEW_REQUIRED"
    assert result["urgency_description"] is None


def test_confirmed_red_is_preserved_with_unrelated_missing_red_observations():
    draft, patient, vitals = baseline()
    draft["observations"] = [
        {"observation_name": "stridor", "status": "YES"},
        {"observation_name": "unresponsive", "status": "NOT_ASSESSED"},
    ]
    draft["candidate_matches"] = [{
        "rule_id": "RED-AB-001", "source_category": "RED",
        "observation_name": "stridor", "description": "Stridor",
    }]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "RED"
    assert "unresponsive" in result["unresolved_required_criteria"]


def test_yellow_candidate_is_retained_while_unresolved_red_requires_review():
    draft, patient, vitals = baseline()
    draft["observations"] = [
        {"observation_name": "wheezing", "status": "YES"},
        {"observation_name": "stridor", "status": "UNKNOWN"},
    ]
    candidate = {
        "rule_id": "YELLOW-AB-002", "source_category": "YELLOW",
        "observation_name": "wheezing", "description": "Wheezing",
    }
    draft["candidate_matches"] = [candidate]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert result["matched_rule_ids"] == ["YELLOW-AB-002"]
    assert "stridor" in result["unresolved_required_criteria"]


def test_yellow_is_not_blocked_by_unrelated_unassessed_yellow_criterion():
    draft, patient, vitals = baseline()
    draft["observations"] = [
        row for row in draft["observations"]
        if row["observation_name"] != "sexual_assault"
    ]
    draft["candidate_matches"] = [{
        "rule_id": "YELLOW-AB-002", "source_category": "YELLOW",
        "observation_name": "wheezing", "description": "Wheezing",
    }]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "YELLOW"
    assert "sexual_assault" in result["missing_observations"]


def test_multiple_yellow_candidates_are_all_retained_when_red_exclusions_are_complete():
    draft, patient, vitals = baseline()
    draft["candidate_matches"] = [
        {"rule_id": "YELLOW-AB-001", "source_category": "YELLOW", "description": "Swelling"},
        {"rule_id": "YELLOW-CIR-001", "source_category": "YELLOW", "description": "Vomits everything"},
    ]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "YELLOW"
    assert result["matched_rule_ids"] == ["YELLOW-AB-001", "YELLOW-CIR-001"]


def test_nonpregnant_patient_does_not_need_pregnancy_only_yellow_item():
    draft, patient, vitals = baseline()
    draft["observations"] = [
        row for row in draft["observations"]
        if row["observation_name"] != "pregnancy_referred_for_complications"
    ]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "GREEN"


@pytest.mark.parametrize("age", [51, 72])
def test_over_50_patient_requires_both_conditional_red_observations(age):
    draft, patient, vitals = baseline()
    patient["age"] = age
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert {"acute_chest_pain", "acute_abdominal_pain"}.issubset(
        set(result["unresolved_required_criteria"])
    )


def test_capillary_refill_is_required_for_green_and_alias_is_supported():
    draft, patient, vitals = baseline()
    draft["observations"] = [
        row for row in draft["observations"]
        if row["observation_name"] != "capillary_refill_time"
    ]
    assert build_provisional_result(draft, patient, vitals)["category"] == "REVIEW_REQUIRED"
    draft["observations"].append({"observation_name": "capillary_refill", "status": "NO"})
    assert build_provisional_result(draft, patient, vitals)["category"] == "GREEN"


def test_missing_required_vital_sign_cannot_establish_green():
    draft, patient, vitals = baseline()
    del vitals["oxygen_saturation"]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert "oxygen_saturation" in result["missing_required_context"]


def test_missing_assessment_symptoms_are_reported_as_context():
    draft, patient, vitals = baseline()
    draft["evaluation_status"] = "incomplete"
    draft["missing_information"] = ["Symptoms"]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert "Symptoms" in result["missing_required_context"]


@pytest.mark.parametrize("age", [11, 11.5, 30.5])
def test_invalid_or_out_of_scope_age_cannot_establish_green(age):
    draft, patient, vitals = baseline()
    patient["age"] = age
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert "age" in result["missing_required_context"]


def test_red_candidate_is_preserved_but_not_categorized_outside_adult_scope():
    draft, patient, vitals = baseline()
    patient["age"] = 11
    draft["candidate_matches"] = [{
        "rule_id": "RED-AB-001", "source_category": "RED",
        "description": "Stridor",
    }]
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert result["matched_rule_ids"] == ["RED-AB-001"]


def test_pregnant_green_eligibility_requires_pregnancy_red_and_yellow_items_and_bp():
    draft, patient, vitals = baseline()
    patient["pregnancy_status"] = "PREGNANT"
    result = build_provisional_result(draft, patient, vitals)
    assert result["category"] == "REVIEW_REQUIRED"
    assert "pregnancy_heavy_bleeding" in result["unresolved_required_criteria"]
    assert "pregnancy_referred_for_complications" not in result["unresolved_required_criteria"]
    assert "systolic_bp" in result["missing_required_context"]
    vitals["systolic_bp"] = 120
    vitals["diastolic_bp"] = 80
    del vitals["systolic_bp"]
    assert "systolic_bp" in build_provisional_result(draft, patient, vitals)["missing_required_context"]
