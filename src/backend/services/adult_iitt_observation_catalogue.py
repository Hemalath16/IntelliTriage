"""
IntelliTriage Adult WHO IITT Observation Catalogue.

DRAFT DEVELOPMENT CATALOGUE.

Purpose:
1. Maintain standard observation identifiers.
2. Record the type of information each observation represents.
3. Identify existing draft rule mappings.
4. Identify observations that still need rule mapping.
5. Validate observation names and accepted statuses.

This catalogue does not diagnose or assign triage categories.
All clinical mappings require supervisor review.
"""

import re


CATALOGUE_VERSION = "WHO-IITT-ADULT-OBSERVATIONS-DRAFT-1"


VALID_OBSERVATION_STATUSES = (
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
)


DRAFT_APPROVAL_STATUS = "PENDING"


def _definition(
    name,
    display_name,
    criterion_group,
    source_section,
    input_group="clinical_observations",
    data_type="status",
    unit=None,
    draft_rule_id=None,
    mapping_status="pending_rule_mapping",
    parent_observation=None,
):
    """
    Create one catalogue entry.

    draft_rule_id is an internal software identifier.
    It is not an official WHO rule identifier.
    """

    return {
        "observation_name": name,
        "display_name": display_name,
        "criterion_group": criterion_group,
        "source_section": source_section,
        "input_group": input_group,
        "data_type": data_type,
        "unit": unit,
        "draft_rule_id": draft_rule_id,
        "mapping_status": mapping_status,
        "parent_observation": parent_observation,
        "clinical_approval_status": DRAFT_APPROVAL_STATUS,
    }


_DEFINITIONS = [

    # --------------------------------------------------
    # RED CRITERIA – GENERAL
    # --------------------------------------------------

    _definition(
        "unresponsive",
        "Unresponsive",
        "RED",
        "Adult IITT - General",
        draft_rule_id="RED-GEN-001",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # RED CRITERIA – AIRWAY AND BREATHING
    # --------------------------------------------------

    _definition(
        "stridor",
        "Stridor",
        "RED",
        "Adult IITT - Airway and Breathing",
        draft_rule_id="RED-AB-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "respiratory_distress",
        "Respiratory distress",
        "RED",
        "Adult IITT - Airway and Breathing",
        draft_rule_id="RED-AB-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "central_cyanosis",
        "Central cyanosis",
        "RED",
        "Adult IITT - Airway and Breathing",
        draft_rule_id="RED-AB-003",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # RED CRITERIA – CIRCULATION
    # --------------------------------------------------

    _definition(
        "capillary_refill_time",
        "Capillary refill time",
        "RED",
        "Adult IITT - Circulation",
        data_type="measurement",
        unit="seconds",
        draft_rule_id="RED-CIR-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "weak_fast_pulse",
        "Weak and fast pulse",
        "RED",
        "Adult IITT - Circulation",
        draft_rule_id="RED-CIR-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "heavy_bleeding",
        "Heavy bleeding",
        "RED",
        "Adult IITT - Circulation",
        draft_rule_id="RED-CIR-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "heart_rate",
        "Heart rate",
        "RED_AND_HIGH_RISK_VITAL",
        "Adult IITT - Circulation and High-Risk Vital Signs",
        input_group="vital_signs",
        data_type="measurement",
        unit="beats/minute",
        draft_rule_id="RED-CIR-004",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # RED CRITERIA – DISABILITY
    # --------------------------------------------------

    _definition(
        "active_convulsions",
        "Active convulsions",
        "RED",
        "Adult IITT - Disability",
        draft_rule_id="RED-DIS-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "altered_mental_status",
        "Altered mental status",
        "RED_COMBINED_DISABILITY",
        "Adult IITT - Disability",
        draft_rule_id="RED-DIS-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "stiff_neck",
        "Stiff neck",
        "RED_COMBINED_DISABILITY",
        "Adult IITT - Disability",
        draft_rule_id="RED-DIS-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "hypothermia_or_fever",
        "Hypothermia or fever",
        "RED_COMBINED_DISABILITY",
        "Adult IITT - Disability",
        draft_rule_id="RED-DIS-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "headache",
        "Headache",
        "RED_COMBINED_DISABILITY",
        "Adult IITT - Disability",
        draft_rule_id="RED-DIS-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "hypoglycaemia",
        "Hypoglycaemia",
        "RED",
        "Adult IITT - Disability",
        draft_rule_id="RED-DIS-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "blood_glucose",
        "Blood glucose",
        "SUPPORTING_MEASUREMENT",
        "Adult IITT - Disability",
        data_type="measurement",
        unit=None,
        mapping_status="supporting_input_only",
    ),

    # --------------------------------------------------
    # RED CRITERIA – OTHER
    # --------------------------------------------------

    _definition(
        "high_risk_trauma",
        "High-risk trauma",
        "RED",
        "Adult IITT - Other Criteria and Reference Card",
        draft_rule_id="RED-OTH-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "poisoning_ingestion_or_dangerous_chemical_exposure",
        "Poisoning, ingestion or dangerous chemical exposure",
        "RED",
        "Adult IITT - Other Criteria and Reference Card",
        draft_rule_id="RED-OTH-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "threatened_limb",
        "Threatened limb",
        "RED",
        "Adult IITT - Other Criteria and Reference Card",
        draft_rule_id="RED-OTH-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "snake_bite",
        "Snake bite",
        "RED",
        "Adult IITT - Other Criteria",
        draft_rule_id="RED-OTH-004",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "acute_chest_pain",
        "Acute chest pain",
        "RED",
        "Adult IITT - Other Criteria",
        draft_rule_id="RED-OTH-005A",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "acute_abdominal_pain",
        "Acute abdominal pain",
        "RED",
        "Adult IITT - Other Criteria",
        draft_rule_id="RED-OTH-005B",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "ecg_acute_ischaemia",
        "ECG with acute ischaemia",
        "RED",
        "Adult IITT - Other Criteria",
        draft_rule_id="RED-OTH-006",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "violent_or_aggressive",
        "Violent or aggressive behaviour",
        "RED",
        "Adult IITT - Other Criteria",
        draft_rule_id="RED-OTH-007",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # RED CRITERIA – PREGNANCY
    # --------------------------------------------------

    _definition(
        "pregnancy_heavy_bleeding",
        "Pregnancy-related heavy bleeding",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_severe_abdominal_pain",
        "Pregnancy-related severe abdominal pain",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_seizures_or_altered_mental_status",
        "Pregnancy-related seizures or altered mental status",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_severe_headache",
        "Pregnancy-related severe headache",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-004",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_visual_changes",
        "Pregnancy-related visual changes",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-005",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_active_labour",
        "Pregnancy-related active labour",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-006",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_trauma",
        "Trauma during pregnancy",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        draft_rule_id="RED-PREG-007",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "systolic_bp",
        "Systolic blood pressure",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        input_group="vital_signs",
        data_type="measurement",
        unit="mmHg",
        draft_rule_id="RED-PREG-008",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "diastolic_bp",
        "Diastolic blood pressure",
        "RED_PREGNANCY",
        "Adult IITT - Pregnancy",
        input_group="vital_signs",
        data_type="measurement",
        unit="mmHg",
        draft_rule_id="RED-PREG-009",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # YELLOW CRITERIA – AIRWAY AND BREATHING
    # --------------------------------------------------

    _definition(
        "mouth_throat_neck_swelling",
        "Mouth, throat or neck swelling",
        "YELLOW",
        "Adult IITT - Airway and Breathing",
        draft_rule_id="YELLOW-AB-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "wheezing",
        "Wheezing",
        "YELLOW",
        "Adult IITT - Airway and Breathing",
        draft_rule_id="YELLOW-AB-002",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # YELLOW CRITERIA – CIRCULATION
    # --------------------------------------------------

    _definition(
        "vomits_everything",
        "Vomits everything",
        "YELLOW",
        "Adult IITT - Circulation",
        draft_rule_id="YELLOW-CIR-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "ongoing_diarrhoea",
        "Ongoing diarrhoea",
        "YELLOW",
        "Adult IITT - Circulation",
        draft_rule_id="YELLOW-CIR-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "unable_to_feed_or_drink",
        "Unable to feed or drink",
        "YELLOW",
        "Adult IITT - Circulation",
        draft_rule_id="YELLOW-CIR-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "severe_pallor",
        "Severe pallor",
        "YELLOW",
        "Adult IITT - Circulation",
        draft_rule_id="YELLOW-CIR-004",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "ongoing_bleeding",
        "Ongoing bleeding",
        "YELLOW",
        "Adult IITT - Circulation",
        draft_rule_id="YELLOW-CIR-005",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "recent_fainting",
        "Recent fainting",
        "YELLOW",
        "Adult IITT - Circulation",
        draft_rule_id="YELLOW-CIR-006",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # YELLOW CRITERIA – DISABILITY
    # --------------------------------------------------

    _definition(
        "altered_mental_status_or_agitation",
        "Altered mental status or agitation",
        "YELLOW",
        "Adult IITT - Disability",
        draft_rule_id="YELLOW-DIS-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "acute_general_weakness",
        "Acute general weakness",
        "YELLOW",
        "Adult IITT - Disability",
        draft_rule_id="YELLOW-DIS-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "acute_focal_neurologic_complaint",
        "Acute focal neurological complaint",
        "YELLOW",
        "Adult IITT - Disability",
        draft_rule_id="YELLOW-DIS-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "acute_visual_disturbance",
        "Acute visual disturbance",
        "YELLOW",
        "Adult IITT - Disability",
        draft_rule_id="YELLOW-DIS-004",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "severe_pain",
        "Severe pain",
        "YELLOW",
        "Adult IITT - Disability",
        draft_rule_id="YELLOW-DIS-005",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # YELLOW CRITERIA – OTHER
    # --------------------------------------------------

    _definition(
        "new_rash_worsening_or_peeling",
        "New worsening or peeling rash",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-001",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "visible_acute_limb_deformity",
        "Visible acute limb deformity",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-002",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "open_fracture",
        "Open fracture",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-003",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "suspected_dislocation",
        "Suspected dislocation",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-004",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "other_trauma_or_burns",
        "Other trauma or burns",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-005",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "urgent_surgical_diagnosis",
        "Known diagnosis requiring urgent surgical intervention",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-006",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "sexual_assault",
        "Sexual assault",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-007",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "acute_testicular_scrotal_pain_or_priapism",
        "Acute testicular or scrotal pain or priapism",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-008",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "unable_to_pass_urine",
        "Unable to pass urine",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-009",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "time_sensitive_prophylaxis_exposure",
        "Exposure requiring time-sensitive prophylaxis",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-010",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "pregnancy_referred_for_complications",
        "Pregnancy referred for complications",
        "YELLOW",
        "Adult IITT - Other Criteria",
        draft_rule_id="YELLOW-OTH-011",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # HIGH-RISK VITAL SIGNS – STEP 3
    # --------------------------------------------------

    _definition(
        "respiratory_rate",
        "Respiratory rate",
        "HIGH_RISK_VITAL",
        "Adult IITT - High-Risk Vital Signs",
        input_group="vital_signs",
        data_type="measurement",
        unit="breaths/minute",
        draft_rule_id="HRV-RESPIRATORY_RATE",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "temperature",
        "Body temperature",
        "HIGH_RISK_VITAL",
        "Adult IITT - High-Risk Vital Signs",
        input_group="vital_signs",
        data_type="measurement",
        unit="degrees Celsius",
        draft_rule_id="HRV-TEMPERATURE",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "oxygen_saturation",
        "Oxygen saturation",
        "HIGH_RISK_VITAL",
        "Adult IITT - High-Risk Vital Signs",
        input_group="vital_signs",
        data_type="measurement",
        unit="percent",
        draft_rule_id="HRV-OXYGEN_SATURATION",
        mapping_status="draft_candidate_rule_present",
    ),

    _definition(
        "avpu",
        "AVPU consciousness level",
        "HIGH_RISK_VITAL",
        "Adult IITT - High-Risk Vital Signs",
        input_group="vital_signs",
        data_type="enum",
        draft_rule_id="HRV-AVPU",
        mapping_status="draft_candidate_rule_present",
    ),

    # --------------------------------------------------
    # REFERENCE CARD – HIGH-RISK TRAUMA DETAILS
    # --------------------------------------------------

    _definition(
        "fall_from_twice_height",
        "Fall from twice the person's height",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "penetrating_trauma",
        "Penetrating trauma",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "crush_injury",
        "Crush injury",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "polytrauma",
        "Polytrauma",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "bleeding_disorder",
        "Known bleeding disorder",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "anticoagulant_use",
        "Anticoagulant use",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "high_speed_motor_vehicle_crash",
        "High-speed motor vehicle crash",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "pedestrian_or_cyclist_hit_by_vehicle",
        "Pedestrian or cyclist hit by a vehicle",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "same_vehicle_occupant_died",
        "Another vehicle occupant died at the scene",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "motor_vehicle_crash_without_seatbelt",
        "Motor vehicle crash without a seatbelt",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    _definition(
        "trapped_or_thrown_from_vehicle",
        "Patient trapped or thrown from a vehicle",
        "REFERENCE_CARD_TRAUMA",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="high_risk_trauma",
    ),

    # --------------------------------------------------
    # REFERENCE CARD – BURN DETAILS
    # --------------------------------------------------

    _definition(
        "burn_depth",
        "Burn depth",
        "REFERENCE_CARD_BURNS",
        "WHO IITT Reference Card",
        data_type="enum",
        mapping_status="pending_rule_decomposition",
        parent_observation="other_trauma_or_burns",
    ),

    _definition(
        "burn_body_surface_area_percent",
        "Estimated burn body surface area",
        "REFERENCE_CARD_BURNS",
        "WHO IITT Reference Card",
        data_type="measurement",
        unit="percent",
        mapping_status="pending_rule_decomposition",
        parent_observation="other_trauma_or_burns",
    ),

    _definition(
        "circumferential_burn",
        "Circumferential burn",
        "REFERENCE_CARD_BURNS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="other_trauma_or_burns",
    ),

    _definition(
        "face_burn",
        "Burn involving the face",
        "REFERENCE_CARD_BURNS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="other_trauma_or_burns",
    ),

    _definition(
        "neck_burn",
        "Burn involving the neck",
        "REFERENCE_CARD_BURNS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="other_trauma_or_burns",
    ),

    _definition(
        "suspected_inhalation_injury",
        "Suspected inhalation injury",
        "REFERENCE_CARD_BURNS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="other_trauma_or_burns",
    ),

    # --------------------------------------------------
    # REFERENCE CARD – THREATENED LIMB DETAILS
    # --------------------------------------------------

    _definition(
        "limb_pulseless",
        "Pulseless limb",
        "REFERENCE_CARD_THREATENED_LIMB",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="threatened_limb",
    ),

    _definition(
        "limb_pain",
        "Painful limb",
        "REFERENCE_CARD_THREATENED_LIMB",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="threatened_limb",
    ),

    _definition(
        "limb_pale",
        "Pale limb",
        "REFERENCE_CARD_THREATENED_LIMB",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="threatened_limb",
    ),

    _definition(
        "limb_weak",
        "Weak limb",
        "REFERENCE_CARD_THREATENED_LIMB",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="threatened_limb",
    ),

    _definition(
        "limb_numb",
        "Numb limb",
        "REFERENCE_CARD_THREATENED_LIMB",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="threatened_limb",
    ),

    _definition(
        "limb_massive_swelling_after_trauma",
        "Massive swelling after trauma",
        "REFERENCE_CARD_THREATENED_LIMB",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="threatened_limb",
    ),

    # --------------------------------------------------
    # REFERENCE CARD – RESPIRATORY DISTRESS DETAILS
    # --------------------------------------------------

    _definition(
        "breathing_very_fast",
        "Very fast breathing",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "breathing_very_slow",
        "Very slow breathing",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "unable_to_talk_unaided",
        "Unable to talk unaided",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "unable_to_walk_unaided",
        "Unable to walk unaided",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "confused_sleepy_or_agitated",
        "Confused, sleepy or agitated presentation",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "accessory_muscle_use_neck",
        "Neck accessory muscle use",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "accessory_muscle_use_intercostal",
        "Intercostal accessory muscle use",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    _definition(
        "accessory_muscle_use_abdominal",
        "Abdominal accessory muscle use",
        "REFERENCE_CARD_RESPIRATORY_DISTRESS",
        "WHO IITT Reference Card",
        mapping_status="pending_rule_decomposition",
        parent_observation="respiratory_distress",
    ),

    # --------------------------------------------------
    # REFERENCE CARD – INGESTION AND EXPOSURE DETAILS
    # --------------------------------------------------

    _definition(
        "suspected_substance",
        "Suspected substance or agent",
        "REFERENCE_CARD_INGESTION",
        "WHO IITT Reference Card",
        data_type="text",
        mapping_status="supporting_input_only",
        parent_observation=(
            "poisoning_ingestion_or_dangerous_chemical_exposure"
        ),
    ),

    _definition(
        "exposure_route",
        "Route of exposure",
        "REFERENCE_CARD_INGESTION",
        "WHO IITT Reference Card",
        data_type="text",
        mapping_status="supporting_input_only",
        parent_observation=(
            "poisoning_ingestion_or_dangerous_chemical_exposure"
        ),
    ),

    _definition(
        "exposure_time",
        "Approximate time of exposure",
        "REFERENCE_CARD_INGESTION",
        "WHO IITT Reference Card",
        data_type="text",
        mapping_status="supporting_input_only",
        parent_observation=(
            "poisoning_ingestion_or_dangerous_chemical_exposure"
        ),
    ),

    _definition(
        "exposure_clinical_signs",
        "Clinical signs related to exposure",
        "REFERENCE_CARD_INGESTION",
        "WHO IITT Reference Card",
        data_type="text",
        mapping_status="supporting_input_only",
        parent_observation=(
            "poisoning_ingestion_or_dangerous_chemical_exposure"
        ),
    ),

    _definition(
        "exposure_considered_high_risk_by_clinician",
        "Clinician-recorded high-risk exposure assessment",
        "REFERENCE_CARD_INGESTION",
        "WHO IITT Reference Card",
        mapping_status="supporting_input_only",
        parent_observation=(
            "poisoning_ingestion_or_dangerous_chemical_exposure"
        ),
    ),

    # --------------------------------------------------
    # PATIENT CONTEXT
    # --------------------------------------------------

    _definition(
        "pregnancy_status",
        "Pregnancy status",
        "PATIENT_CONTEXT",
        "Patient Assessment Context",
        input_group="patient_context",
        data_type="enum",
        mapping_status="supporting_input_only",
    ),

]


# Main catalogue indexed by canonical observation_name.
OBSERVATION_CATALOGUE = {
    item["observation_name"]: item
    for item in _DEFINITIONS
}


def normalize_observation_name(value):
    """Normalize an observation identifier."""

    if not isinstance(value, str):
        return None

    normalized = value.strip().lower()

    return normalized or None


def get_observation_definition(observation_name):
    """Retrieve one observation definition."""

    normalized = normalize_observation_name(observation_name)

    if normalized is None:
        return None

    definition = OBSERVATION_CATALOGUE.get(normalized)

    return dict(definition) if definition else None


def get_all_observation_definitions():
    """Return independent copies of all catalogue entries."""

    return [
        dict(item)
        for item in OBSERVATION_CATALOGUE.values()
    ]


def get_observations_by_group(criterion_group):
    """Retrieve definitions belonging to one criterion group."""

    if not isinstance(criterion_group, str):
        return []

    normalized_group = criterion_group.strip().upper()

    return [
        dict(item)
        for item in OBSERVATION_CATALOGUE.values()
        if item["criterion_group"] == normalized_group
    ]


def get_pending_rule_mappings():
    """Return observations that still need rule decomposition."""

    return [
        dict(item)
        for item in OBSERVATION_CATALOGUE.values()
        if item["mapping_status"] == "pending_rule_decomposition"
    ]


def validate_observation_catalogue(clinical_observations):
    """
    Validate observation identifiers against the draft catalogue.

    This function is independent of the existing assessment validator.
    It does not change the live triage engine.

    It verifies:
    - list structure
    - observation object structure
    - known observation names
    - duplicate names
    - accepted observation statuses
    """

    errors = []
    unknown_observations = []
    duplicate_observations = []
    normalized_observations = []
    seen_names = set()

    if not isinstance(clinical_observations, list):
        return {
            "is_valid": False,
            "errors": ["Clinical observations must be a list."],
            "unknown_observations": [],
            "duplicate_observations": [],
            "normalized_observations": [],
        }

    for index, item in enumerate(clinical_observations):

        if not isinstance(item, dict):
            errors.append(
                f"Observation at position {index} must be an object."
            )
            continue

        name = normalize_observation_name(
            item.get("observation_name")
        )

        if name is None:
            errors.append(
                f"Observation at position {index} "
                "requires a valid observation_name."
            )
            continue

        if name in seen_names:
            duplicate_observations.append(name)
            errors.append(
                f"Duplicate observation: {name}."
            )
            continue

        seen_names.add(name)

        if name not in OBSERVATION_CATALOGUE:
            unknown_observations.append(name)
            errors.append(
                f"Unknown observation identifier: {name}."
            )
            continue

        status = item.get("status")

        if not isinstance(status, str):
            errors.append(
                f"Observation {name} requires a valid status."
            )
            continue

        normalized_status = status.strip().upper()

        if normalized_status not in VALID_OBSERVATION_STATUSES:
            errors.append(
                f"Observation {name} has an unsupported status."
            )
            continue

        normalized_item = dict(item)
        normalized_item["observation_name"] = name
        normalized_item["status"] = normalized_status

        normalized_observations.append(normalized_item)

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "unknown_observations": unknown_observations,
        "duplicate_observations": duplicate_observations,
        "normalized_observations": normalized_observations,
    }


def get_catalogue_summary():
    """Return development coverage statistics."""

    definitions = list(OBSERVATION_CATALOGUE.values())

    return {
        "catalogue_version": CATALOGUE_VERSION,
        "total_observations": len(definitions),
        "draft_candidate_rule_present": sum(
            item["mapping_status"] == "draft_candidate_rule_present"
            for item in definitions
        ),
        "supporting_input_only": sum(
            item["mapping_status"] == "supporting_input_only"
            for item in definitions
        ),
        "pending_rule_decomposition": sum(
            item["mapping_status"] == "pending_rule_decomposition"
            for item in definitions
        ),
        "clinical_approval_status": DRAFT_APPROVAL_STATUS,
        "classification_enabled": False,
    }