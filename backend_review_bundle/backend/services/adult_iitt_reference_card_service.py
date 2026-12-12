"""
WHO Adult IITT Reference Card Evaluator.

DRAFT SHADOW MODE ONLY.

Covers:
- High-risk trauma
- Major burns
- Threatened limb
- Adult respiratory distress
- High-risk ingestion/exposure

This module identifies candidate matches for clinical review.
It does not assign final triage categories or urgency.
"""

from services.adult_iitt_observation_catalogue import (
    validate_observation_catalogue,
)


REFERENCE_CARD_SOURCE = (
    "https://cdn.who.int/media/docs/default-source/"
    "integrated-health-services-%28ihs%29/csy/iitt/"
    "iitt_reference-card09165e1c-0df5-472d-ab53-45506191a7bd.pdf"
)

CLASSIFICATION_ENABLED = False


TRAUMA_OBSERVATIONS = {
    "fall_from_twice_height",
    "penetrating_trauma",
    "crush_injury",
    "polytrauma",
    "bleeding_disorder",
    "anticoagulant_use",
    "high_speed_motor_vehicle_crash",
    "pedestrian_or_cyclist_hit_by_vehicle",
    "same_vehicle_occupant_died",
    "motor_vehicle_crash_without_seatbelt",
    "trapped_or_thrown_from_vehicle",
}


RESPIRATORY_DISTRESS_OBSERVATIONS = {
    "breathing_very_fast",
    "breathing_very_slow",
    "unable_to_talk_unaided",
    "unable_to_walk_unaided",
    "confused_sleepy_or_agitated",
    "accessory_muscle_use_neck",
    "accessory_muscle_use_intercostal",
    "accessory_muscle_use_abdominal",
}


THREATENED_LIMB_ASSOCIATED_FINDINGS = {
    "limb_pale",
    "limb_weak",
    "limb_numb",
    "limb_massive_swelling_after_trauma",
}


INGESTION_SUPPORTING_OBSERVATIONS = {
    "suspected_substance",
    "exposure_route",
    "exposure_time",
    "exposure_clinical_signs",
}


def _numeric(value):
    """Return a finite numeric value, or None."""

    if isinstance(value, bool):
        return None

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if number != number or number in (float("inf"), float("-inf")):
        return None

    return number


def _observation_map(observations):
    """Build an observation lookup dictionary."""

    return {
        item["observation_name"]: item
        for item in observations
    }


def _get_item(observations, name):
    return observations.get(name)


def _status(observations, name):
    item = _get_item(observations, name)

    if not isinstance(item, dict):
        return None

    return item.get("status")


def _is_yes(observations, name):
    return _status(observations, name) == "YES"


def _is_unassessed(observations, name):
    return _status(observations, name) in {
        "UNKNOWN",
        "NOT_ASSESSED",
    }


def _make_candidate(rule_id, group, description, evidence, review_notes=None):
    return {
        "rule_id": rule_id,
        "source_category": "RED",
        "criterion_group": group,
        "description": description,
        "evidence": sorted(set(evidence)),
        "review_notes": review_notes or [],
        "source": REFERENCE_CARD_SOURCE,
        "approved_for_automated_use": False,
        "clinical_approval_status": "PENDING",
    }


def _evaluate_trauma(observations):
    matches = []
    unresolved = []

    positive_findings = [
        name
        for name in TRAUMA_OBSERVATIONS
        if _is_yes(observations, name)
    ]

    if "penetrating_trauma" in positive_findings:
        unresolved.append(
            "penetrating_trauma_distal_injury_exception_not_structured"
        )

    if positive_findings:
        matches.append(
            _make_candidate(
                "REF-RED-TRAUMA-001",
                "REFERENCE_CARD_TRAUMA",
                "High-risk trauma candidate based on documented trauma findings",
                positive_findings,
                [
                    "Penetrating trauma exception requires separate confirmation."
                    if "penetrating_trauma" in positive_findings
                    else "Clinical review of the recorded trauma mechanism is required."
                ],
            )
        )

    return matches, unresolved


def _evaluate_burns(observations, patient):
    matches = []
    unresolved = []

    burn_fields = {
        "burn_depth",
        "burn_body_surface_area_percent",
        "circumferential_burn",
        "face_burn",
        "neck_burn",
        "suspected_inhalation_injury",
    }

    burn_evidence = [
        name
        for name in burn_fields
        if _is_yes(observations, name)
    ]

    parent_burn = _is_yes(observations, "other_trauma_or_burns")

    bsa_item = _get_item(
        observations,
        "burn_body_surface_area_percent",
    )

    bsa_value = None
    bsa_exceeds_threshold = False

    if isinstance(bsa_item, dict):
        bsa_value = _numeric(bsa_item.get("value"))
        unit = bsa_item.get("unit")

        if bsa_value is not None:
            normalized_unit = (
                unit.strip().lower()
                if isinstance(unit, str)
                else ""
            )

            if normalized_unit not in {
                "%",
                "percent",
                "percentage",
            }:
                unresolved.append(
                    "burn_body_surface_area_unit_requires_confirmation"
                )
            else:
                bsa_exceeds_threshold = bsa_value > 15

            if (
                bsa_exceeds_threshold
                and bsa_item.get("status") == "NO"
            ):
                unresolved.append(
                    "burn_bsa_status_conflicts_with_measurement"
                )

        elif bsa_item.get("status") == "YES":
            unresolved.append(
                "burn_bsa_positive_without_numeric_measurement"
            )

    burn_documented = (
        parent_burn
        or bool(burn_evidence)
        or (bsa_value is not None and bsa_value > 0)
    )

    if not burn_documented:
        return matches, unresolved

    criteria_met = []

    if bsa_exceeds_threshold:
        criteria_met.append(
            "burn_body_surface_area_percent"
        )

    for field in (
        "suspected_inhalation_injury",
        "circumferential_burn",
        "face_burn",
        "neck_burn",
    ):
        if _is_yes(observations, field):
            criteria_met.append(field)

    age = None

    if isinstance(patient, dict):
        age = _numeric(patient.get("age"))

    if age is not None and age > 70:
        criteria_met.append("patient_age_over_70_with_burn")

    depth_item = _get_item(observations, "burn_depth")

    depth_value = None

    if isinstance(depth_item, dict):
        raw_depth = depth_item.get("value")

        if isinstance(raw_depth, str):
            depth_value = (
                raw_depth.strip()
                .lower()
                .replace("-", "_")
                .replace(" ", "_")
            )

    valid_depths = {
        "partial_thickness",
        "full_thickness",
    }

    depth_confirmed = (
        _status(observations, "burn_depth") == "YES"
        and depth_value in valid_depths
    )

    if not criteria_met:
        if _is_unassessed(observations, "burn_depth"):
            unresolved.append(
                "burn_depth_not_assessed"
            )

        return matches, unresolved

    if not depth_confirmed:
        unresolved.append(
            "major_burn_depth_requires_partial_or_full_thickness_confirmation"
        )

    matches.append(
        _make_candidate(
            "REF-RED-BURNS-001",
            "REFERENCE_CARD_BURNS",
            "Potential major burn candidate based on documented findings",
            criteria_met,
            (
                []
                if depth_confirmed
                else [
                    "Burn depth is not confirmed as partial or full thickness."
                ]
            ),
        )
    )

    return matches, unresolved


def _evaluate_threatened_limb(observations):
    matches = []
    unresolved = []

    if _is_yes(observations, "limb_pulseless"):
        matches.append(
            _make_candidate(
                "REF-RED-LIMB-001",
                "REFERENCE_CARD_THREATENED_LIMB",
                "Pulseless limb candidate",
                ["limb_pulseless"],
            )
        )

        return matches, unresolved

    painful = _is_yes(observations, "limb_pain")

    associated_findings = [
        name
        for name in THREATENED_LIMB_ASSOCIATED_FINDINGS
        if _is_yes(observations, name)
    ]

    if painful and associated_findings:
        matches.append(
            _make_candidate(
                "REF-RED-LIMB-001",
                "REFERENCE_CARD_THREATENED_LIMB",
                "Painful limb with an associated threatened-limb finding",
                ["limb_pain"] + associated_findings,
            )
        )

        return matches, unresolved

    if painful:
        unknown_findings = [
            name
            for name in THREATENED_LIMB_ASSOCIATED_FINDINGS
            if _is_unassessed(observations, name)
        ]

        if unknown_findings:
            unresolved.append(
                "threatened_limb_associated_findings_incomplete"
            )

    if associated_findings and not painful:
        if _is_unassessed(observations, "limb_pain"):
            unresolved.append(
                "threatened_limb_pain_status_not_assessed"
            )

    return matches, unresolved


def _evaluate_respiratory_distress(observations):
    matches = []
    unresolved = []

    positive_findings = [
        name
        for name in RESPIRATORY_DISTRESS_OBSERVATIONS
        if _is_yes(observations, name)
    ]

    if positive_findings:
        parent_status = _status(
            observations,
            "respiratory_distress",
        )

        review_notes = []

        if parent_status == "NO":
            unresolved.append(
                "respiratory_distress_parent_conflicts_with_positive_sign"
            )

            review_notes.append(
                "A supporting respiratory distress sign is positive "
                "while the parent observation is recorded as NO."
            )

        matches.append(
            _make_candidate(
                "REF-RED-RESP-001",
                "REFERENCE_CARD_RESPIRATORY_DISTRESS",
                "Adult respiratory distress candidate based on reference-card signs",
                positive_findings,
                review_notes,
            )
        )

    return matches, unresolved


def _evaluate_ingestion_exposure(observations):
    matches = []
    unresolved = []

    clinician_assessment = _status(
        observations,
        "exposure_considered_high_risk_by_clinician",
    )

    if clinician_assessment == "YES":
        matches.append(
            _make_candidate(
                "REF-RED-EXPOSURE-001",
                "REFERENCE_CARD_INGESTION",
                "High-risk ingestion or exposure recorded by clinician",
                ["exposure_considered_high_risk_by_clinician"],
            )
        )

    supporting_details = [
        name
        for name in INGESTION_SUPPORTING_OBSERVATIONS
        if _is_yes(observations, name)
    ]

    if supporting_details and clinician_assessment in {
        None,
        "UNKNOWN",
        "NOT_ASSESSED",
    }:
        unresolved.append(
            "ingestion_exposure_requires_clinician_risk_assessment"
        )

    return matches, unresolved


def evaluate_adult_iitt_reference_card(
    clinical_observations,
    patient=None,
):
    """
    Evaluate detailed WHO reference-card observations.

    All matches remain draft candidates requiring review.
    """

    catalogue_result = validate_observation_catalogue(
        clinical_observations
    )

    if not isinstance(clinical_observations, list):
        return {
            "evaluation_status": "incomplete",
            "classification_enabled": False,
            "candidate_matches": [],
            "unresolved_criteria": [],
            "unassessed_observations": [],
            "unknown_observations": [],
            "validation_errors": catalogue_result["errors"],
            "mapping_coverage": {},
        }

    observations_list = catalogue_result[
        "normalized_observations"
    ]

    observations = _observation_map(observations_list)

    unassessed = [
        item["observation_name"]
        for item in observations_list
        if item["status"] in {
            "UNKNOWN",
            "NOT_ASSESSED",
        }
    ]

    candidate_matches = []
    unresolved = []

    evaluators = [
        _evaluate_trauma(observations),
        _evaluate_burns(observations, patient),
        _evaluate_threatened_limb(observations),
        _evaluate_respiratory_distress(observations),
        _evaluate_ingestion_exposure(observations),
    ]

    for matches, issues in evaluators:
        candidate_matches.extend(matches)
        unresolved.extend(issues)

    return {
        "evaluation_status": "draft_shadow_only",
        "classification_enabled": False,
        "reference_card_source": REFERENCE_CARD_SOURCE,
        "candidate_matches": candidate_matches,
        "unresolved_criteria": sorted(set(unresolved)),
        "unassessed_observations": unassessed,
        "unknown_observations": catalogue_result[
            "unknown_observations"
        ],
        "duplicate_observations": catalogue_result[
            "duplicate_observations"
        ],
        "validation_errors": catalogue_result["errors"],
        "mapping_coverage": {
            "high_risk_trauma": "draft_candidate_mapping",
            "major_burns": "draft_candidate_mapping",
            "threatened_limb": "draft_candidate_mapping",
            "adult_respiratory_distress": "draft_candidate_mapping",
            "high_risk_ingestion_exposure": "clinician_assessment_required",
        },
        "clinical_approval_status": "PENDING",
        "reason": (
            "Reference-card candidate evaluation completed. "
            "Matches are not approved clinical classifications."
        ),
    }