import re

from services.adult_iitt_observation_catalogue import (
    CATALOGUE_VERSION,
    VALID_OBSERVATION_STATUSES,
    OBSERVATION_CATALOGUE,
    get_observation_definition,
    get_all_observation_definitions,
    get_observations_by_group,
    get_pending_rule_mappings,
    validate_observation_catalogue,
    get_catalogue_summary,
)


def test_catalogue_has_a_version():
    assert CATALOGUE_VERSION
    assert CATALOGUE_VERSION.startswith("WHO-IITT-ADULT")


def test_catalogue_is_not_empty():
    assert len(OBSERVATION_CATALOGUE) > 0


def test_observation_names_are_unique_snake_case():
    names = list(OBSERVATION_CATALOGUE.keys())

    assert len(names) == len(set(names))

    for name in names:
        assert re.fullmatch(
            r"[a-z][a-z0-9_]*",
            name,
        )


def test_existing_draft_rule_observations_are_in_catalogue():

    expected_names = {
        "unresponsive",
        "stridor",
        "respiratory_distress",
        "central_cyanosis",
        "weak_fast_pulse",
        "heavy_bleeding",
        "active_convulsions",
        "hypoglycaemia",
        "high_risk_trauma",
        "poisoning_ingestion_or_dangerous_chemical_exposure",
        "threatened_limb",
        "snake_bite",
        "ecg_acute_ischaemia",
        "violent_or_aggressive",
        "mouth_throat_neck_swelling",
        "wheezing",
        "vomits_everything",
        "ongoing_diarrhoea",
        "unable_to_feed_or_drink",
        "severe_pallor",
        "ongoing_bleeding",
        "recent_fainting",
        "altered_mental_status_or_agitation",
        "acute_general_weakness",
        "acute_focal_neurologic_complaint",
        "acute_visual_disturbance",
        "severe_pain",
        "new_rash_worsening_or_peeling",
        "visible_acute_limb_deformity",
        "open_fracture",
        "suspected_dislocation",
        "other_trauma_or_burns",
        "urgent_surgical_diagnosis",
        "sexual_assault",
        "acute_testicular_scrotal_pain_or_priapism",
        "unable_to_pass_urine",
        "time_sensitive_prophylaxis_exposure",
        "pregnancy_referred_for_complications",
    }

    assert expected_names.issubset(
        set(OBSERVATION_CATALOGUE.keys())
    )


def test_combined_disability_observations_are_in_catalogue():

    names = {
        "altered_mental_status",
        "stiff_neck",
        "hypothermia_or_fever",
        "headache",
    }

    for name in names:
        result = get_observation_definition(name)

        assert result is not None
        assert result["criterion_group"] == (
            "RED_COMBINED_DISABILITY"
        )
        assert result["draft_rule_id"] == "RED-DIS-002"


def test_all_observations_remain_unapproved():

    for item in get_all_observation_definitions():
        assert item["clinical_approval_status"] == "PENDING"


def test_pending_reference_card_mappings_are_identified():

    pending = get_pending_rule_mappings()

    assert len(pending) > 0

    for item in pending:
        assert item["mapping_status"] == (
            "pending_rule_decomposition"
        )


def test_get_observations_by_group():

    results = get_observations_by_group("RED")

    assert len(results) > 0

    assert all(
        item["criterion_group"] == "RED"
        for item in results
    )


def test_valid_known_observation_is_accepted():

    result = validate_observation_catalogue([
        {
            "observation_name": " STRIDOR ",
            "status": " yes ",
            "value": None,
            "unit": None,
        }
    ])

    assert result["is_valid"] is True

    assert result["normalized_observations"][0][
        "observation_name"
    ] == "stridor"

    assert result["normalized_observations"][0][
        "status"
    ] == "YES"


def test_unknown_observation_is_rejected():

    result = validate_observation_catalogue([
        {
            "observation_name": "unknown_clinical_finding",
            "status": "YES",
        }
    ])

    assert result["is_valid"] is False

    assert "unknown_clinical_finding" in (
        result["unknown_observations"]
    )


def test_duplicate_observations_are_rejected():

    result = validate_observation_catalogue([
        {
            "observation_name": "stridor",
            "status": "YES",
        },
        {
            "observation_name": " STRIDOR ",
            "status": "NO",
        },
    ])

    assert result["is_valid"] is False

    assert "stridor" in result["duplicate_observations"]


def test_invalid_observation_status_is_rejected():

    result = validate_observation_catalogue([
        {
            "observation_name": "stridor",
            "status": "MAYBE",
        }
    ])

    assert result["is_valid"] is False


def test_all_four_observation_statuses_are_supported():

    assert set(VALID_OBSERVATION_STATUSES) == {
        "YES",
        "NO",
        "NOT_ASSESSED",
        "UNKNOWN",
    }


def test_invalid_observation_list_is_rejected():

    result = validate_observation_catalogue({
        "observation_name": "stridor",
        "status": "YES",
    })

    assert result["is_valid"] is False


def test_catalogue_summary_reports_classification_disabled():

    result = get_catalogue_summary()

    assert result["total_observations"] == len(
        OBSERVATION_CATALOGUE
    )

    assert result["classification_enabled"] is False

    assert result["clinical_approval_status"] == "PENDING"


def test_get_observation_returns_independent_copy():

    first = get_observation_definition("stridor")
    first["display_name"] = "Changed test value"

    second = get_observation_definition("stridor")

    assert second["display_name"] == "Stridor"