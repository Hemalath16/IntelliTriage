
from datetime import datetime, timezone
from services.adult_iitt_input_service import validate_adult_iitt_input

from services.triage_rules_service import evaluate_triage_assessment


ALLOWED_URGENCY_LEVELS = ["Emergency", "Urgent", "Routine"]


def validate_engine_input(patient, symptoms, vital_signs):
    errors = []

    if not isinstance(patient, dict):
        errors.append("Patient information must be an object.")

    if not isinstance(symptoms, list):
        errors.append("Symptoms must be a list.")
    elif not symptoms:
        errors.append("At least one symptom is required.")

    if not isinstance(vital_signs, dict):
        errors.append("Vital signs must be an object.")

    if isinstance(symptoms, list):
        for index, symptom in enumerate(symptoms):
            if not isinstance(symptom, dict):
                errors.append(
                    f"Symptom at position {index} must be an object."
                )
            elif not symptom.get("symptom_name"):
                errors.append(
                    f"Symptom at position {index} requires a symptom name."
                )

    return {
        "is_valid": len(errors) == 0,
        "validation_errors": errors
    }


def validate_engine_output(result):
    if not isinstance(result, dict):
        return {
            "is_valid": False,
            "error": "Triage engine output must be an object."
        }

    if result.get("evaluation_status") != "completed":
        return {
            "is_valid": False,
            "error": "Evaluation is not completed."
        }

    if result.get("urgency_level") not in ALLOWED_URGENCY_LEVELS:
        return {
            "is_valid": False,
            "error": "Invalid urgency level."
        }

    for field in [
        "red_flags",
        "possible_conditions",
        "missing_information"
    ]:
        if not isinstance(result.get(field), list):
            return {
                "is_valid": False,
                "error": f"{field} must be a list."
            }

    explanation = result.get("explanation")

    if not isinstance(explanation, dict):
        return {
            "is_valid": False,
            "error": "Explanation must be an object."
        }

    if not explanation.get("summary"):
        return {
            "is_valid": False,
            "error": "Explanation summary is required."
        }

    if not explanation.get("clinical_rule_explanation"):
        return {
            "is_valid": False,
            "error": "Clinical rule explanation is required."
        }

    return {
        "is_valid": True,
        "error": None
    }



def run_triage_engine(patient, symptoms, vital_signs):
    validation = validate_engine_input(
        patient,
        symptoms,
        vital_signs
    )

    if not validation["is_valid"]:
        return {
            "evaluation_status": "incomplete",
            "is_complete": False,
            "urgency_level": None,
            "possible_conditions": [],
            "red_flags": [],
            "missing_information": validation["validation_errors"],
            "explanation": {
                "summary": "Assessment information is incomplete or invalid.",
                "clinical_rule_explanation": "Clinical engine was not executed."
            },
            "evaluated_at": datetime.now(timezone.utc).isoformat()
        }

    adult_validation = validate_adult_iitt_input(
        patient,
        symptoms,
        vital_signs
    )

    if not adult_validation["is_valid"]:
        return {
            "evaluation_status": "incomplete",
            "is_complete": False,
            "urgency_level": None,
            "possible_conditions": [],
            "red_flags": [],
            "missing_information": adult_validation["missing_information"],
            "explanation": {
                "summary": "Adult IITT assessment information is incomplete or invalid.",
                "clinical_rule_explanation": (
                    "Input validation failed. Clinical classification was not performed."
                )
            },
            "evaluated_at": datetime.now(timezone.utc).isoformat()
        }

    assessment = evaluate_triage_assessment(
        patient,
        symptoms,
        vital_signs
    )

    return {
        "evaluation_status": assessment.get(
            "evaluation_status",
            "awaiting_clinical_rules"
        ),
        "is_complete": assessment.get("is_complete", False),
        "urgency_level": None,
        "possible_conditions": assessment.get("possible_conditions", []),
        "red_flags": assessment.get("red_flags", []),
        "missing_information": assessment.get("missing_information", []),
        "explanation": assessment.get(
            "explanation",
            {
                "summary": "Clinical classification is pending.",
                "clinical_rule_explanation": "No approved clinical engine is connected."
            }
        ),
        "evaluated_at": datetime.now(timezone.utc).isoformat()
    }
