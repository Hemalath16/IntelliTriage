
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

    if not isinstance(explanation.get("summary"), str) or not explanation["summary"].strip():
        return {
            "is_valid": False,
            "error": "Explanation summary is required."
        }

    if (
        not isinstance(
            explanation.get("clinical_rule_explanation"), str
        )
        or not explanation["clinical_rule_explanation"].strip()
    ):
        return {
            "is_valid": False,
            "error": "Clinical rule explanation is required."
        }

    return {
        "is_valid": True,
        "error": None
    }



def run_triage_engine(patient, symptoms, vital_signs):

    evaluated_at = datetime.now(timezone.utc).isoformat()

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
                "clinical_rule_explanation": (
                    "Clinical engine was not executed because "
                    "the input validation failed."
                )
            },
            "evaluated_at": evaluated_at
        }

    assessment = evaluate_triage_assessment(
        patient,
        symptoms,
        vital_signs
    )

    if not isinstance(assessment, dict):
        return {
            "evaluation_status": "engine_error",
            "is_complete": False,
            "urgency_level": None,
            "possible_conditions": [],
            "red_flags": [],
            "missing_information": [],
            "explanation": {
                "summary": "Clinical assessment could not be processed.",
                "clinical_rule_explanation": (
                    "The connected triage engine returned an invalid response."
                )
            },
            "evaluated_at": evaluated_at
        }

    evaluation_status = assessment.get(
        "evaluation_status",
        "awaiting_clinical_rules"
    )

    # Do not accept a completed assessment without validating
    # the complete clinical engine output.
    if evaluation_status == "completed":

        engine_validation = validate_engine_output(assessment)

        if not engine_validation["is_valid"]:
            return {
                "evaluation_status": "invalid_engine_output",
                "is_complete": False,
                "urgency_level": None,
                "possible_conditions": [],
                "red_flags": [],
                "missing_information": [
                    engine_validation["error"]
                ],
                "explanation": {
                    "summary": "Clinical engine output failed validation.",
                    "clinical_rule_explanation": (
                        "The assessment cannot be treated as completed "
                        "or saved until valid engine output is received."
                    )
                },
                "evaluated_at": evaluated_at
            }

        # Pass through the validated clinical classification.
        return {
            "evaluation_status": "completed",
            "is_complete": assessment.get("is_complete", True),
            "urgency_level": assessment["urgency_level"],
            "possible_conditions": assessment["possible_conditions"],
            "red_flags": assessment["red_flags"],
            "missing_information": assessment["missing_information"],
            "explanation": assessment["explanation"],
            "evaluated_at": evaluated_at
        }

    # Pending or incomplete assessments must never receive
    # an invented urgency classification.
    return {
        "evaluation_status": evaluation_status,
        "is_complete": assessment.get("is_complete", False),
        "urgency_level": None,
        "possible_conditions": assessment.get("possible_conditions", []),
        "red_flags": assessment.get("red_flags", []),
        "missing_information": assessment.get("missing_information", []),
        "explanation": assessment.get(
            "explanation",
            {
                "summary": "Clinical classification is pending.",
                "clinical_rule_explanation": (
                    "No approved clinical engine output is available."
                )
            }
        ),
        "evaluated_at": evaluated_at
    }
