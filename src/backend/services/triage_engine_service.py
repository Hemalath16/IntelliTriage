
from datetime import datetime, timezone

from services.adult_iitt_input_service import (
    validate_adult_iitt_input,
)

from services.adult_iitt_rules_service import (
    evaluate_adult_iitt_rules,
)

from services.department_recommendation_service import (
    recommend_department,
)

from services.triage_rules_service import evaluate_triage_assessment


ALLOWED_URGENCY_LEVELS = ["Emergency", "Urgent", "Routine"]


def validate_engine_input(
    patient,
    symptoms,
    vital_signs,
    clinical_observations=None,
):
    """
    Validate all adult IITT assessment inputs.

    This function validates data completeness and structure only.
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

    # Validate every supplied symptom entry.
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
    """Validate the structure of a completed clinical engine result."""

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
    Run the existing triage engine after validating adult IITT input.

    Clinical classification remains dependent on approved clinical rules.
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
            "explanation": {
                "summary": (
                    "Assessment information is incomplete or invalid."
                ),
                "clinical_rule_explanation": (
                    "The clinical assessment was not executed because "
                    "adult IITT input validation failed."
                )
            },
            "evaluated_at": evaluated_at
        }

        # If structured clinical observations are supplied,
    # send them to the adult IITT rules framework.
    if clinical_observations is not None:

        adult_iitt_result = evaluate_adult_iitt_rules(
            clinical_observations
        )

        if adult_iitt_result["evaluation_status"] != "awaiting_clinical_approval":
            return {
                "evaluation_status": adult_iitt_result["evaluation_status"],
                "is_complete": False,
                "urgency_level": None,
                "possible_conditions": [],
                "red_flags": [],
                "missing_information": adult_iitt_result.get(
                    "validation_errors", []
                ),
                "clinical_observations": adult_iitt_result.get(
                    "observations", []
                ),
                "explanation": {
                    "summary": (
                        "Clinical observations require correction."
                    ),
                    "clinical_rule_explanation": (
                        adult_iitt_result["reason"]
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
            "clinical_observations": adult_iitt_result["observations"],
            "requires_clinician_review": True,
            "explanation": {
                "summary": (
                    "Clinical observations were received and validated. "
                    "Automated classification is pending clinical approval."
                ),
                "clinical_rule_explanation": adult_iitt_result["reason"]
            },
            "evaluated_at": evaluated_at
        }

    # Preserve the existing three-argument evaluation path
    # for requests that do not supply structured observations.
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
                "summary": (
                    "Clinical assessment could not be processed."
                ),
                "clinical_rule_explanation": (
                    "The connected triage engine returned "
                    "an invalid response."
                )
            },
            "evaluated_at": evaluated_at
        }

    evaluation_status = assessment.get(
        "evaluation_status",
        "awaiting_clinical_rules"
    )

    # A completed result must pass output validation.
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
                    "summary": (
                        "Clinical engine output failed validation."
                    ),
                    "clinical_rule_explanation": (
                        "The assessment cannot be treated as completed "
                        "or saved until valid engine output is received."
                    )
                },
                "evaluated_at": evaluated_at
            }

        department_result = recommend_department(
        clinical_presentation=(
                assessment.get("clinical_presentation")
            )
        )

        return {
            "evaluation_status": "completed",
            "is_complete": assessment.get("is_complete", True),
            "urgency_level": assessment["urgency_level"],
            "possible_conditions": assessment["possible_conditions"],
            "red_flags": assessment["red_flags"],
            "missing_information": assessment["missing_information"],
            "department_recommendation": {
                "status": department_result["recommendation_status"],
                "department": department_result["department"],
                "speciality": department_result["speciality"],
                "requires_clinician_review": True,
                "reason": department_result["reason"]
            },
            "explanation": assessment["explanation"],
            "evaluated_at": evaluated_at
        }

    # Never invent urgency for pending or incomplete assessments.
    return {
        "evaluation_status": evaluation_status,
        "is_complete": assessment.get("is_complete", False),
        "urgency_level": None,
        "possible_conditions": assessment.get(
            "possible_conditions", []
        ),
        "red_flags": assessment.get("red_flags", []),
        "missing_information": assessment.get(
            "missing_information", []
        ),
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
