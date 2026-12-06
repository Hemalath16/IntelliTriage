
from datetime import datetime, timezone

from services.explanation_service import generate_assessment_explanation


ALLOWED_URGENCY_LEVELS = [
    "Emergency",
    "Urgent",
    "Routine"
]


def validate_assessment_input(patient, symptoms, vital_signs):
    errors = []

    if not isinstance(patient, dict):
        errors.append("Patient information must be an object.")

    if not isinstance(symptoms, list) or not symptoms:
        errors.append("At least one symptom is required.")

    if not isinstance(vital_signs, dict):
        errors.append("Vital signs must be an object.")

    return {
        "is_valid": len(errors) == 0,
        "validation_errors": errors
    }


def detect_missing_information(patient, symptoms, vital_signs):
    missing = []

    if patient.get("age") is None and not patient.get("date_of_birth"):
        missing.append("Age")

    if not patient.get("gender"):
        missing.append("Sex")

    if symptoms and not any(
        isinstance(item, dict) and item.get("duration")
        for item in symptoms
    ):
        missing.append("Symptom duration")

    if not vital_signs:
        missing.append("Vital signs not provided")

    return missing


def evaluate_triage_assessment(patient, symptoms, vital_signs):

    validation = validate_assessment_input(
        patient,
        symptoms,
        vital_signs
    )

    safe_patient = patient if isinstance(patient, dict) else {}
    safe_symptoms = symptoms if isinstance(symptoms, list) else []
    safe_vitals = vital_signs if isinstance(vital_signs, dict) else {}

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
            "evaluated_at": datetime.now(timezone.utc).isoformat()
        }

    missing_information = detect_missing_information(
        safe_patient,
        safe_symptoms,
        safe_vitals
    )

    is_complete = len(missing_information) == 0

    explanation = generate_assessment_explanation(
        safe_patient,
        safe_symptoms,
        safe_vitals,
        missing_information,
        "awaiting_clinical_rules"
    )

    return {
        "evaluation_status": "awaiting_clinical_rules",
        "is_complete": is_complete,
        "urgency_level": None,
        "possible_conditions": [],
        "red_flags": [],
        "missing_information": missing_information,
        "explanation": explanation,
        "evaluated_at": datetime.now(timezone.utc).isoformat()
    }
