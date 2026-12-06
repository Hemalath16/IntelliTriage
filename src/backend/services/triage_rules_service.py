
from datetime import datetime, timezone

from services.explanation_service import generate_assessment_explanation
from services.missing_info_service import check_missing_information


def validate_assessment_input(patient, symptoms, vital_signs):
    errors = []

    if not isinstance(patient, dict):
        errors.append("Patient information must be an object.")

    if not isinstance(symptoms, list) or not symptoms:
        errors.append("At least one symptom is required.")

    if not isinstance(vital_signs, dict):
        errors.append("Vital signs must be an object.")

    if isinstance(symptoms, list):
        for index, symptom in enumerate(symptoms):
            if not isinstance(symptom, dict):
                errors.append(
                    f"Symptom at position {index} must be an object."
                )
            elif (
                not isinstance(symptom.get("symptom_name"), str)
                or not symptom["symptom_name"].strip()
            ):
                errors.append(
                    f"Symptom at position {index} requires a valid symptom name."
                )

    return {
        "is_valid": len(errors) == 0,
        "validation_errors": errors
    }


def evaluate_triage_assessment(patient, symptoms, vital_signs):
    """
    Validate assessment information and identify missing fields.

    This service does not perform clinical diagnosis,
    urgency classification or red-flag prediction.
    """

    validation = validate_assessment_input(
        patient,
        symptoms,
        vital_signs
    )

    safe_patient = patient if isinstance(patient, dict) else {}
    safe_symptoms = symptoms if isinstance(symptoms, list) else []
    safe_vitals = vital_signs if isinstance(vital_signs, dict) else {}

    evaluated_at = datetime.now(timezone.utc).isoformat()

    # Stop processing structurally invalid input.
    if not validation["is_valid"]:

        missing_information = validation["validation_errors"]

        explanation = generate_assessment_explanation(
            safe_patient,
            safe_symptoms,
            safe_vitals,
            missing_information,
            "incomplete"
        )

        return {
            "evaluation_status": "incomplete",
            "is_complete": False,
            "urgency_level": None,
            "possible_conditions": [],
            "red_flags": [],
            "missing_information": missing_information,
            "explanation": explanation,
            "evaluated_at": evaluated_at
        }

    # Use the same completeness rules as the clinical
    # assessment-completeness API.
    completeness = check_missing_information(
        safe_patient,
        safe_symptoms,
        safe_vitals
    )

    missing_information = completeness["missing_information"]

    explanation = generate_assessment_explanation(
        safe_patient,
        safe_symptoms,
        safe_vitals,
        missing_information,
        "awaiting_clinical_rules"
    )

    return {
        "evaluation_status": "awaiting_clinical_rules",
        "is_complete": completeness["is_complete"],
        "urgency_level": None,
        "possible_conditions": [],
        "red_flags": [],
        "missing_information": missing_information,
        "explanation": explanation,
        "evaluated_at": evaluated_at
    }
