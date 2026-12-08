
"""
IntelliTriage assessment engine.

Validates adult IITT assessment inputs and returns an
awaiting-clinical-approval response.

IMPORTANT:
Automated clinical classification is disabled until
formal clinical supervisor approval is obtained.

This module must not assign urgency levels or invoke
legacy automatic classification rules while disabled.
"""

from datetime import datetime, timezone

from services.adult_iitt_input_service import (
    validate_adult_iitt_input,
)


AUTOMATED_CLASSIFICATION_ENABLED = False

ALLOWED_URGENCY_LEVELS = [
    "Emergency",
    "Urgent",
    "Routine",
]


def validate_engine_input(
    patient,
    symptoms,
    vital_signs,
    clinical_observations=None,
):
    """
    Validate adult IITT assessment inputs.

    This function checks data structure and completeness only.
    It does not assign clinical urgency.
    """

    validation = validate_adult_iitt_input(
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
    )

    errors = list(validation.get("errors", []))
    missing = list(validation.get("missing_information", []))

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
                    f"Symptom at position {index} "
                    "requires a valid symptom name."
                )

    return {
        "is_valid": not errors and not missing,
        "validation_errors": errors,
        "missing_information": missing,
    }


def validate_engine_output(result):
    """
    Validate the structure of a completed clinical engine result.

    Retained for future use after clinical approval.
    It does not enable classification.
    """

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

    if (
        not isinstance(explanation.get("summary"), str)
        or not explanation["summary"].strip()
    ):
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


def run_triage_engine(
    patient,
    symptoms,
    vital_signs,
    clinical_observations=None,
):
    """
    Validate assessment input without performing classification.

    All valid assessments remain awaiting clinical approval.
    No legacy classification service is called.
    """

    evaluated_at = datetime.now(timezone.utc).isoformat()

    validation = validate_engine_input(
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
    )

    if not validation["is_valid"]:

        missing_information = list(
            validation["missing_information"]
        )

        missing_information.extend(
            validation["validation_errors"]
        )

        return {
            "evaluation_status": "incomplete",
            "is_complete": False,
            "urgency_level": None,
            "possible_conditions": [],
            "red_flags": [],
            "missing_information": missing_information,
            "requires_clinician_review": True,
            "classification_enabled": False,
            "explanation": {
                "summary": (
                    "Assessment information is incomplete or invalid."
                ),
                "clinical_rule_explanation": (
                    "The assessment was not classified because "
                    "input validation failed."
                )
            },
            "evaluated_at": evaluated_at
        }

    return {
        "evaluation_status": "awaiting_clinical_approval",
        "is_complete": True,
        "urgency_level": None,
        "possible_conditions": [],
        "red_flags": [],
        "missing_information": [],
        "clinical_observations": clinical_observations or [],
        "requires_clinician_review": True,
        "classification_enabled": AUTOMATED_CLASSIFICATION_ENABLED,
        "explanation": {
            "summary": (
                "Assessment information was received and validated. "
                "Automated classification is disabled pending "
                "clinical supervisor approval."
            ),
            "clinical_rule_explanation": (
                "No urgency level or clinical classification has "
                "been generated. A qualified clinician must review "
                "the collected information."
            )
        },
        "evaluated_at": evaluated_at
    }
