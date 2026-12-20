
"""
IntelliTriage Adult WHO IITT Candidate Rules Evaluator.

DRAFT SHADOW MODE ONLY.

Identifies candidate matches against the WHO adult IITT poster.
Does not assign a final triage category or urgency.

Automated classification remains disabled pending clinical approval.
"""

import math
from datetime import datetime

from services.adult_iitt_input_service import (
    validate_adult_iitt_input,
)


RULESET_VERSION = "WHO-IITT-ADULT-20200326-v6-DRAFT-1"

WHO_ADULT_POSTER_URL = (
    "https://cdn.who.int/media/docs/default-source/"
    "integrated-health-services-%28ihs%29/csy/iitt/iitt_adult.pdf"
)

WHO_REFERENCE_CARD_URL = (
    "https://cdn.who.int/media/docs/default-source/"
    "integrated-health-services-%28ihs%29/csy/iitt/"
    "iitt_reference-card09165e1c-0df5-472d-ab53-45506191a7bd.pdf"
)

CLASSIFICATION_ENABLED = False

VALID_OBSERVATION_STATUSES = {
    "YES", "NO", "NOT_ASSESSED", "UNKNOWN"
}


RED_OBSERVATION_RULES = {
    "unresponsive": ("RED-GEN-001", "Unresponsive"),
    "stridor": ("RED-AB-001", "Stridor"),
    "respiratory_distress": ("RED-AB-002", "Respiratory distress"),
    "central_cyanosis": ("RED-AB-003", "Central cyanosis"),
    "weak_fast_pulse": ("RED-CIR-001", "Weak and fast pulse"),
    "heavy_bleeding": ("RED-CIR-002", "Heavy bleeding"),
    "active_convulsions": ("RED-DIS-001", "Active convulsions"),
    "hypoglycaemia": ("RED-DIS-003", "Hypoglycaemia"),
    "high_risk_trauma": ("RED-OTH-001", "High-risk trauma"),
    "poisoning_ingestion_or_dangerous_chemical_exposure": (
        "RED-OTH-002",
        "Poisoning, ingestion or dangerous chemical exposure",
    ),
    "threatened_limb": ("RED-OTH-003", "Threatened limb"),
    "snake_bite": ("RED-OTH-004", "Snake bite"),
    "ecg_acute_ischaemia": (
        "RED-OTH-006",
        "ECG with acute ischaemia, if done",
    ),
    "violent_or_aggressive": (
        "RED-OTH-007",
        "Violent or aggressive behaviour",
    ),
}


YELLOW_OBSERVATION_RULES = {
    "mouth_throat_neck_swelling": (
        "YELLOW-AB-001",
        "Swelling or mass of mouth, throat or neck",
    ),
    "wheezing": ("YELLOW-AB-002", "Wheezing without RED criteria"),
    "vomits_everything": ("YELLOW-CIR-001", "Vomits everything"),
    "ongoing_diarrhoea": ("YELLOW-CIR-002", "Ongoing diarrhoea"),
    "unable_to_feed_or_drink": (
        "YELLOW-CIR-003",
        "Unable to feed or drink",
    ),
    "severe_pallor": (
        "YELLOW-CIR-004",
        "Severe pallor without RED criteria",
    ),
    "ongoing_bleeding": (
        "YELLOW-CIR-005",
        "Ongoing bleeding without RED criteria",
    ),
    "recent_fainting": ("YELLOW-CIR-006", "Recent fainting"),
    "altered_mental_status_or_agitation": (
        "YELLOW-DIS-001",
        "Altered mental status or agitation without RED criteria",
    ),
    "acute_general_weakness": (
        "YELLOW-DIS-002",
        "Acute general weakness",
    ),
    "acute_focal_neurologic_complaint": (
        "YELLOW-DIS-003",
        "Acute focal neurological complaint",
    ),
    "acute_visual_disturbance": (
        "YELLOW-DIS-004",
        "Acute visual disturbance",
    ),
    "severe_pain": (
        "YELLOW-DIS-005",
        "Severe pain without RED criteria",
    ),
    "new_rash_worsening_or_peeling": (
        "YELLOW-OTH-001",
        "New rash worsening over hours or peeling",
    ),
    "visible_acute_limb_deformity": (
        "YELLOW-OTH-002",
        "Visible acute limb deformity",
    ),
    "open_fracture": ("YELLOW-OTH-003", "Open fracture"),
    "suspected_dislocation": (
        "YELLOW-OTH-004",
        "Suspected dislocation",
    ),
    "other_trauma_or_burns": (
        "YELLOW-OTH-005",
        "Other trauma or burns without RED criteria",
    ),
    "urgent_surgical_diagnosis": (
        "YELLOW-OTH-006",
        "Known diagnosis requiring urgent surgical intervention",
    ),
    "sexual_assault": ("YELLOW-OTH-007", "Sexual assault"),
    "acute_testicular_scrotal_pain_or_priapism": (
        "YELLOW-OTH-008",
        "Acute testicular or scrotal pain or priapism",
    ),
    "unable_to_pass_urine": (
        "YELLOW-OTH-009",
        "Unable to pass urine",
    ),
    "time_sensitive_prophylaxis_exposure": (
        "YELLOW-OTH-010",
        "Exposure requiring time-sensitive prophylaxis",
    ),
    "pregnancy_referred_for_complications": (
        "YELLOW-OTH-011",
        "Pregnancy referred for complications",
    ),
}


COMBINED_DISABILITY_OBSERVATIONS = {
    "altered_mental_status",
    "stiff_neck",
    "hypothermia_or_fever",
    "headache",
}


PREGNANCY_RED_RULES = {
    "pregnancy_heavy_bleeding": (
        "RED-PREG-001",
        "Pregnant patient with heavy bleeding",
    ),
    "pregnancy_severe_abdominal_pain": (
        "RED-PREG-002",
        "Pregnant patient with severe abdominal pain",
    ),
    "pregnancy_seizures_or_altered_mental_status": (
        "RED-PREG-003",
        "Pregnant patient with seizures or altered mental status",
    ),
    "pregnancy_severe_headache": (
        "RED-PREG-004",
        "Pregnant patient with severe headache",
    ),
    "pregnancy_visual_changes": (
        "RED-PREG-005",
        "Pregnant patient with visual changes",
    ),
    "pregnancy_active_labour": (
        "RED-PREG-006",
        "Pregnant patient in active labour",
    ),
    "pregnancy_trauma": (
        "RED-PREG-007",
        "Pregnant patient with trauma",
    ),
}


def _empty_result(
    status,
    reason,
    validation_errors=None,
    missing_information=None,
    observations=None,
    unresolved_context=None,
):
    """Return a consistent candidate-evaluation response."""

    return {
        "category": None,
        "urgency_level": None,
        "evaluation_status": status,
        "requires_clinician_review": True,
        "classification_enabled": False,
        "ruleset_version": RULESET_VERSION,
        "source": WHO_ADULT_POSTER_URL,
        "reference_card_source": WHO_REFERENCE_CARD_URL,
        "validation_errors": validation_errors or [],
        "missing_information": missing_information or [],
        "observations": observations or [],
        "candidate_matches": [],
        "high_risk_vital_signs": [],
        "unassessed_observations": [],
        "unresolved_criteria": [],
        "unresolved_context": unresolved_context or [],
        "low_acuity_eligibility": "NOT_ESTABLISHED",
        "assessment_context_received": False,
        "reason": reason,
    }


def _is_numeric(value):
    if isinstance(value, bool):
        return False

    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _is_valid_iso_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return False

    timestamp = value.strip()

    if "T" not in timestamp.upper():
        return False

    try:
        parsed = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )
    except (ValueError, OverflowError):
        return False


def validate_clinical_observations(clinical_observations):
    errors = []

    if not isinstance(clinical_observations, list):
        return {
            "is_valid": False,
            "errors": [
                "Clinical observations must be provided as a list."
            ],
            "observations": [],
        }

    normalized = []
    seen = set()

    for index, item in enumerate(clinical_observations):

        if not isinstance(item, dict):
            errors.append(
                f"Observation at position {index} must be an object."
            )
            continue

        name = item.get("observation_name")

        if not isinstance(name, str) or not name.strip():
            errors.append(
                f"Observation at position {index} "
                "requires observation_name."
            )
            continue

        name = name.strip().lower()

        if name in seen:
            errors.append(f"Duplicate observation: {name}.")
            continue

        seen.add(name)

        status = item.get("status")

        if not isinstance(status, str):
            errors.append(f"Observation {name} requires a status.")
            continue

        status = status.strip().upper()

        if status not in VALID_OBSERVATION_STATUSES:
            errors.append(f"Observation {name} has an invalid status.")
            continue

        value = item.get("value")

        if value is not None and not isinstance(
            value, (str, int, float, bool)
        ):
            errors.append(f"Observation {name} has an invalid value.")

        if isinstance(value, float) and not math.isfinite(value):
            errors.append(f"Observation {name} value must be finite.")

        unit = item.get("unit")
        notes = item.get("notes")
        recorded_at = item.get("recorded_at")

        if unit is not None and not isinstance(unit, str):
            errors.append(f"Observation {name} unit must be text.")

        if notes is not None and not isinstance(notes, str):
            errors.append(f"Observation {name} notes must be text.")

        if recorded_at is not None and not _is_valid_iso_datetime(
            recorded_at
        ):
            errors.append(
                f"Observation {name} recorded_at must be a "
                "timezone-aware ISO 8601 timestamp."
            )

        normalized.append({
            "observation_name": name,
            "status": status,
            "value": value,
            "unit": unit,
            "notes": notes,
            "recorded_at": (
                recorded_at.strip()
                if isinstance(recorded_at, str)
                else recorded_at
            ),
        })

    return {
        "is_valid": not errors,
        "errors": errors,
        "observations": normalized,
    }


def _observation_map(observations):
    return {
        item["observation_name"]: item
        for item in observations
    }


def _is_yes(observations, name):
    item = observations.get(name)
    return isinstance(item, dict) and item.get("status") == "YES"


def _candidate(rule_id, category, name, description, step):
    return {
        "rule_id": rule_id,
        "source_category": category,
        "observation_name": name,
        "description": description,
        "source_step": step,
        "approved_for_automated_use": False,
    }


def _get_red_observation_matches(observations):
    matches = []
    unresolved = []

    for name, (rule_id, description) in RED_OBSERVATION_RULES.items():

        if _is_yes(observations, name):
            matches.append(
                _candidate(rule_id, "RED", name, description, "Step 1")
            )

    disability_hits = [
        name
        for name in COMBINED_DISABILITY_OBSERVATIONS
        if _is_yes(observations, name)
    ]

    if len(disability_hits) >= 2:
        matches.append(
            _candidate(
                "RED-DIS-002",
                "RED",
                "combined_disability_criteria",
                "Any two of altered mental status, stiff neck, "
                "hypothermia or fever, and headache",
                "Step 1",
            )
        )

    capillary = (
        observations.get("capillary_refill_time")
        or observations.get("capillary_refill")
    )

    if isinstance(capillary, dict):

        value = capillary.get("value")
        status = capillary.get("status")

        if _is_numeric(value):
            value = float(value)

            if value > 3:
                matches.append(
                    _candidate(
                        "RED-CIR-003",
                        "RED",
                        capillary["observation_name"],
                        "Capillary refill greater than 3 seconds",
                        "Step 1",
                    )
                )

                if status == "NO":
                    unresolved.append(
                        "capillary_refill_status_conflicts_with_measurement"
                    )

            elif status == "YES":
                unresolved.append(
                    "capillary_refill_status_conflicts_with_measurement"
                )

        elif status == "YES":
            unresolved.append(
                "capillary_refill_positive_without_numeric_measurement"
            )

    return matches, unresolved


def _get_red_measurement_matches(
    observations,
    patient,
    vital_signs,
):
    matches = []

    heart_rate = vital_signs.get("heart_rate")

    if _is_numeric(heart_rate):
        heart_rate = float(heart_rate)

        if heart_rate < 50 or heart_rate > 150:
            matches.append(
                _candidate(
                    "RED-CIR-004",
                    "RED",
                    "heart_rate",
                    "Heart rate below 50 or above 150",
                    "Step 1",
                )
            )

    age = patient.get("age")

    if _is_numeric(age) and float(age) > 50:

        if _is_yes(observations, "acute_chest_pain"):
            matches.append(
                _candidate(
                    "RED-OTH-005A",
                    "RED",
                    "acute_chest_pain",
                    "Acute chest pain in a patient older than 50",
                    "Step 1",
                )
            )

        if _is_yes(observations, "acute_abdominal_pain"):
            matches.append(
                _candidate(
                    "RED-OTH-005B",
                    "RED",
                    "acute_abdominal_pain",
                    "Acute abdominal pain in a patient older than 50",
                    "Step 1",
                )
            )

    return matches


def _get_pregnancy_red_matches(observations, patient, vital_signs):
    matches = []

    pregnancy_status = patient.get("pregnancy_status")

    if (
        not isinstance(pregnancy_status, str)
        or pregnancy_status.strip().upper() != "PREGNANT"
    ):
        return matches

    for name, (rule_id, description) in PREGNANCY_RED_RULES.items():

        if _is_yes(observations, name):
            matches.append(
                _candidate(rule_id, "RED", name, description, "Step 1")
            )

    systolic = vital_signs.get("systolic_bp")
    diastolic = vital_signs.get("diastolic_bp")

    if _is_numeric(systolic) and float(systolic) >= 160:
        matches.append(
            _candidate(
                "RED-PREG-008",
                "RED",
                "systolic_bp",
                "Pregnant patient with SBP at least 160 mmHg",
                "Step 1",
            )
        )

    if _is_numeric(diastolic) and float(diastolic) >= 110:
        matches.append(
            _candidate(
                "RED-PREG-009",
                "RED",
                "diastolic_bp",
                "Pregnant patient with DBP at least 110 mmHg",
                "Step 1",
            )
        )

    return matches


def _get_yellow_observation_matches(observations, patient=None):
    matches = []

    for name, (rule_id, description) in YELLOW_OBSERVATION_RULES.items():

        if (
            name == "pregnancy_referred_for_complications"
            and (
                not isinstance(patient, dict)
                or str(patient.get("pregnancy_status") or "").strip().upper()
                != "PREGNANT"
            )
        ):
            continue

        if _is_yes(observations, name):
            matches.append(
                _candidate(
                    rule_id,
                    "YELLOW",
                    name,
                    description,
                    "Step 2",
                )
            )

    return matches


def _get_high_risk_vital_signs(vital_signs):
    findings = []

    checks = [
        (
            "heart_rate",
            "HR <60 or >130",
            lambda value: value < 60 or value > 130,
        ),
        (
            "respiratory_rate",
            "RR <10 or >30",
            lambda value: value < 10 or value > 30,
        ),
        (
            "temperature",
            "Temperature <36 or >39 degrees Celsius",
            lambda value: value < 36 or value > 39,
        ),
        (
            "oxygen_saturation",
            "SpO2 <92 percent",
            lambda value: value < 92,
        ),
    ]

    for field, threshold, predicate in checks:

        value = vital_signs.get(field)

        if _is_numeric(value) and predicate(float(value)):
            findings.append({
                "rule_id": f"HRV-{field.upper()}",
                "vital_sign": field,
                "value": float(value),
                "threshold": threshold,
                "source_step": "Step 3",
                "recommended_action": (
                    "up_triage_or_immediate_supervising_clinician_review"
                ),
                "approved_for_automated_use": False,
            })

    avpu = vital_signs.get("avpu")

    if isinstance(avpu, str) and avpu.strip().upper() != "A":
        findings.append({
            "rule_id": "HRV-AVPU",
            "vital_sign": "avpu",
            "value": avpu.strip().upper(),
            "threshold": "AVPU other than A",
            "source_step": "Step 3",
            "recommended_action": (
                "up_triage_or_immediate_supervising_clinician_review"
            ),
            "approved_for_automated_use": False,
        })

    return findings


def evaluate_adult_iitt_rules(
    clinical_observations,
    *,
    patient=None,
    symptoms=None,
    vital_signs=None,
):
    """
    Identify candidate matches in RED -> YELLOW -> Step 3 order.

    Never assigns a final category or urgency.
    """

    observation_result = validate_clinical_observations(
        clinical_observations
    )

    observations = observation_result["observations"]

    if not observation_result["is_valid"]:
        result = _empty_result(
            status="incomplete",
            reason="Invalid observations; no candidate evaluation performed.",
            validation_errors=observation_result["errors"],
            observations=observations,
        )
        return result

    # Evaluate observation-only criteria before validating unrelated patient,
    # symptom and vital-sign fields. A missing measurement must not erase a
    # separately recorded RED observation. These remain draft candidates only.
    observation_map = _observation_map(observations)
    observation_red_matches, observation_unresolved = (
        _get_red_observation_matches(observation_map)
    )
    observation_yellow_matches = (
        [] if observation_red_matches
        else _get_yellow_observation_matches(observation_map, patient)
    )

    context_values = [patient, symptoms, vital_signs]
    context_supplied = any(value is not None for value in context_values)

    if context_supplied and not all(
        value is not None for value in context_values
    ):
        if isinstance(patient, dict):
            observation_red_matches.extend(
                _get_red_measurement_matches(
                    observation_map,
                    patient,
                    vital_signs if isinstance(vital_signs, dict) else {},
                )
            )
            observation_red_matches.extend(
                _get_pregnancy_red_matches(
                    observation_map,
                    patient,
                    vital_signs if isinstance(vital_signs, dict) else {},
                )
            )
            if observation_red_matches:
                observation_yellow_matches = []
        result = _empty_result(
            status="incomplete",
            reason="The complete assessment context was not supplied.",
            validation_errors=[
                "Patient, symptoms and vital signs must be supplied together."
            ],
            observations=observations,
            unresolved_context=["incomplete_assessment_context"],
        )
        result["candidate_matches"] = (
            observation_red_matches or observation_yellow_matches
        )
        result["unresolved_criteria"] = observation_unresolved
        return result

    unassessed = [
        item["observation_name"]
        for item in observations
        if item["status"] in {"UNKNOWN", "NOT_ASSESSED"}
    ]

    if not context_supplied:
        result = _empty_result(
            status="awaiting_clinical_approval",
            reason="A full assessment context is required.",
            observations=observations,
            unresolved_context=[
                "patient_symptoms_and_vital_signs_not_supplied"
            ],
        )
        result["unassessed_observations"] = unassessed
        result["candidate_matches"] = observation_red_matches or observation_yellow_matches
        result["unresolved_criteria"] = observation_unresolved
        return result

    context_validation = validate_adult_iitt_input(
        patient,
        symptoms,
        vital_signs,
        observations,
    )

    if not context_validation["is_valid"]:
        result = _empty_result(
            status="incomplete",
            reason=(
                "The complete assessment is missing or invalid. "
                "No candidate evaluation was performed."
            ),
            validation_errors=context_validation["errors"],
            missing_information=context_validation["missing_information"],
            observations=observations,
        )
        result["unassessed_observations"] = unassessed
        result["assessment_context_received"] = True
        contextual_red = []
        if isinstance(patient, dict):
            contextual_red = _get_red_measurement_matches(
                observation_map, patient,
                vital_signs if isinstance(vital_signs, dict) else {},
            )
            contextual_red.extend(_get_pregnancy_red_matches(
                observation_map, patient,
                vital_signs if isinstance(vital_signs, dict) else {},
            ))
        all_red_matches = observation_red_matches + contextual_red
        result["candidate_matches"] = all_red_matches or observation_yellow_matches
        result["unresolved_criteria"] = observation_unresolved
        return result

    normalized_patient = dict(patient)
    normalized_vitals = dict(vital_signs)

    pregnancy_status = normalized_patient.get("pregnancy_status")

    if isinstance(pregnancy_status, str):
        normalized_patient["pregnancy_status"] = (
            pregnancy_status.strip().upper()
        )

    avpu = normalized_vitals.get("avpu")

    if isinstance(avpu, str):
        normalized_vitals["avpu"] = avpu.strip().upper()

    unresolved_context = []

    if normalized_patient.get("pregnancy_status") in (None, "UNKNOWN"):
        unresolved_context.append("pregnancy_status_unknown")

    # Step 1: RED candidate matches.
    red_matches = observation_red_matches
    unresolved_criteria = observation_unresolved

    red_matches.extend(
        _get_red_measurement_matches(
            observation_map,
            normalized_patient,
            normalized_vitals,
        )
    )

    red_matches.extend(
        _get_pregnancy_red_matches(
            observation_map,
            normalized_patient,
            normalized_vitals,
        )
    )

    candidate_matches = list(red_matches)

    # Step 2: YELLOW is examined only when no RED candidate exists.
    yellow_matches = []

    if not red_matches:
        yellow_matches = _get_yellow_observation_matches(
            observation_map, normalized_patient
        )
        candidate_matches.extend(yellow_matches)

    # Step 3: High-risk vital signs are examined only when
    # no RED or YELLOW candidate exists.
    high_risk_findings = []

    if not red_matches and not yellow_matches:
        high_risk_findings = _get_high_risk_vital_signs(
            normalized_vitals
        )

    return {
        "category": None,
        "urgency_level": None,
        "evaluation_status": "awaiting_clinical_approval",
        "requires_clinician_review": True,
        "classification_enabled": False,
        "ruleset_version": RULESET_VERSION,
        "source": WHO_ADULT_POSTER_URL,
        "reference_card_source": WHO_REFERENCE_CARD_URL,
        "candidate_matches": candidate_matches,
        "high_risk_vital_signs": high_risk_findings,
        "unassessed_observations": unassessed,
        "unresolved_criteria": unresolved_criteria,
        "unresolved_context": unresolved_context,
        "missing_information": [],
        "validation_errors": [],
        "observations": observations,
        "assessment_context_received": True,
        "low_acuity_eligibility": "NOT_ESTABLISHED",
        "reason": (
            "Draft shadow evaluation completed. Candidate matches "
            "are not an approved clinical classification. Final "
            "category and urgency remain disabled pending clinical approval."
        ),
    }
