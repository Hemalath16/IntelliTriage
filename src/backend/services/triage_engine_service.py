<<<<<<< HEAD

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

=======
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
from datetime import datetime, timezone

from services.adult_iitt_input_service import (
    validate_adult_iitt_input,
)


<<<<<<< HEAD
AUTOMATED_CLASSIFICATION_ENABLED = False

=======
from services.adult_iitt_reference_card_service import (
    evaluate_adult_iitt_reference_card,
)

from services.department_recommendation_service import (
    recommend_department,
)

from services.triage_rules_service import (
    evaluate_triage_assessment,
)


>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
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
<<<<<<< HEAD
    """
    Validate adult IITT assessment inputs.

    This function checks data structure and completeness only.
    It does not assign clinical urgency.
    """
=======
    """Validate adult IITT assessment structure and completeness."""
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948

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
            "error": "Triage engine output must be an object.",
        }

    if result.get("evaluation_status") != "completed":
        return {
            "is_valid": False,
            "error": "Evaluation is not completed.",
        }

    if result.get("urgency_level") not in ALLOWED_URGENCY_LEVELS:
        return {
            "is_valid": False,
            "error": "Invalid urgency level.",
        }

    for field in [
        "red_flags",
        "possible_conditions",
        "missing_information",
    ]:
        if not isinstance(result.get(field), list):
            return {
                "is_valid": False,
                "error": f"{field} must be a list.",
            }

    explanation = result.get("explanation")

    if not isinstance(explanation, dict):
        return {
            "is_valid": False,
            "error": "Explanation must be an object.",
        }

    if (
        not isinstance(explanation.get("summary"), str)
        or not explanation["summary"].strip()
    ):
        return {
            "is_valid": False,
            "error": "Explanation summary is required.",
        }

    if (
        not isinstance(
            explanation.get("clinical_rule_explanation"), str
        )
        or not explanation["clinical_rule_explanation"].strip()
    ):
        return {
            "is_valid": False,
            "error": "Clinical rule explanation is required.",
        }

    return {
        "is_valid": True,
        "error": None,
    }


def _pending_result(
    evaluation_status,
    evaluated_at,
    missing_information=None,
    clinical_observations=None,
    explanation_summary=None,
    explanation_detail=None,
    is_complete=False,
    clinical_rule_review=None,
):
    """Build a consistent non-classified result."""

    result = {
        "evaluation_status": evaluation_status,
        "is_complete": is_complete,
        "urgency_level": None,
        "possible_conditions": [],
        "red_flags": [],
        "missing_information": missing_information or [],
        "clinical_observations": clinical_observations or [],
        "requires_clinician_review": True,
        "explanation": {
            "summary": (
                explanation_summary
                or "Clinical classification is pending."
            ),
            "clinical_rule_explanation": (
                explanation_detail
                or "No approved clinical classification was performed."
            ),
        },
        "evaluated_at": evaluated_at,
    }

    if clinical_rule_review is not None:
        result["clinical_rule_review"] = clinical_rule_review

    return result


def _merge_candidates(primary, additional):
    """Merge draft candidate lists without duplicating identical entries."""

    merged = []
    seen = set()

    for item in list(primary or []) + list(additional or []):

        if not isinstance(item, dict):
            continue

        key = (
            item.get("rule_id"),
            item.get("criterion_group"),
            tuple(item.get("evidence", [])),
            item.get("observation_name"),
        )

        if key in seen:
            continue

        seen.add(key)
        merged.append(item)

    return merged


def run_triage_engine(
    patient,
    symptoms,
    vital_signs,
    clinical_observations=None,
):
    """
<<<<<<< HEAD
    Validate assessment input without performing classification.

    All valid assessments remain awaiting clinical approval.
    No legacy classification service is called.
=======
    Run the existing triage engine after input validation.

    Adult IITT and reference-card evaluators operate in
    draft shadow mode only.

    They cannot assign a final category or urgency.
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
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

<<<<<<< HEAD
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
=======
        return _pending_result(
            evaluation_status="incomplete",
            evaluated_at=evaluated_at,
            missing_information=missing_information,
            explanation_summary=(
                "Assessment information is incomplete or invalid."
            ),
            explanation_detail=(
                "The clinical assessment was not executed because "
                "adult IITT input validation failed."
            ),
        )

    if clinical_observations is not None:

        adult_iitt_result = evaluate_adult_iitt_rules(
            clinical_observations,
            patient=patient,
            symptoms=symptoms,
            vital_signs=vital_signs,
        )

        if (
            adult_iitt_result.get("evaluation_status")
            != "awaiting_clinical_approval"
        ):

            missing_information = list(
                adult_iitt_result.get("missing_information") or []
            )

            missing_information.extend(
                adult_iitt_result.get("validation_errors") or []
            )

            return _pending_result(
                evaluation_status=adult_iitt_result.get(
                    "evaluation_status", "incomplete"
                ),
                evaluated_at=evaluated_at,
                missing_information=missing_information,
                clinical_observations=adult_iitt_result.get(
                    "observations", []
                ),
                explanation_summary=(
                    "Clinical observations require correction."
                ),
                explanation_detail=adult_iitt_result.get(
                    "reason",
                    "Observation evaluation did not complete.",
                ),
            )

        # Evaluate reference-card supporting observations.
        reference_card_result = (
            evaluate_adult_iitt_reference_card(
                clinical_observations,
                patient=patient,
            )
        )

        reference_candidates = reference_card_result.get(
            "candidate_matches", []
        )

        combined_candidates = _merge_candidates(
            adult_iitt_result.get("candidate_matches", []),
            reference_candidates,
        )

        reference_unresolved = list(
            reference_card_result.get("unresolved_criteria", [])
        )

        reference_unresolved.extend(
            reference_card_result.get("validation_errors", [])
        )

        # Candidate matches are returned for draft review only.
        # They are never copied into the final red_flags field.
        clinical_rule_review = {
            "mode": "draft_shadow_only",
            "classification_enabled": False,
            "ruleset_version": adult_iitt_result.get(
                "ruleset_version"
            ),
            "candidate_matches": combined_candidates,
            "high_risk_vital_signs": adult_iitt_result.get(
                "high_risk_vital_signs", []
            ),
            "unassessed_observations": adult_iitt_result.get(
                "unassessed_observations", []
            ),
            "unresolved_criteria": list(
                adult_iitt_result.get("unresolved_criteria", [])
            ),
            "unresolved_context": adult_iitt_result.get(
                "unresolved_context", []
            ),
            "low_acuity_eligibility": adult_iitt_result.get(
                "low_acuity_eligibility", "NOT_ESTABLISHED"
            ),
            "reference_card_review": {
                "evaluation_status": reference_card_result.get(
                    "evaluation_status"
                ),
                "classification_enabled": False,
                "candidate_matches": reference_candidates,
                "unresolved_criteria": sorted(
                    set(reference_unresolved)
                ),
                "unassessed_observations": (
                    reference_card_result.get(
                        "unassessed_observations", []
                    )
                ),
                "unknown_observations": (
                    reference_card_result.get(
                        "unknown_observations", []
                    )
                ),
                "duplicate_observations": (
                    reference_card_result.get(
                        "duplicate_observations", []
                    )
                ),
                "mapping_coverage": (
                    reference_card_result.get(
                        "mapping_coverage", {}
                    )
                ),
                "clinical_approval_status": "PENDING",
            },
            "clinical_approval_status": "PENDING",
        }

        return _pending_result(
            evaluation_status="awaiting_clinical_approval",
            evaluated_at=evaluated_at,
            clinical_observations=adult_iitt_result.get(
                "observations", []
            ),
            explanation_summary=(
                "Assessment information was validated. "
                "Draft clinical rule and reference-card reviews are available."
            ),
            explanation_detail=(
                "The returned candidate matches are for clinical review "
                "only. No final triage category or urgency was assigned."
            ),
            is_complete=True,
            clinical_rule_review=clinical_rule_review,
        )

    # Preserve the existing three-argument evaluation path.
    assessment = evaluate_triage_assessment(
        patient,
        symptoms,
        vital_signs,
    )

    if not isinstance(assessment, dict):
        return _pending_result(
            evaluation_status="engine_error",
            evaluated_at=evaluated_at,
            explanation_summary=(
                "Clinical assessment could not be processed."
            ),
            explanation_detail=(
                "The connected triage service returned an invalid response."
            ),
        )

    evaluation_status = assessment.get(
        "evaluation_status",
        "awaiting_clinical_rules",
    )

    if evaluation_status == "completed":

        engine_validation = validate_engine_output(assessment)

        if not engine_validation["is_valid"]:
            return _pending_result(
                evaluation_status="invalid_engine_output",
                evaluated_at=evaluated_at,
                missing_information=[
                    engine_validation["error"]
                ],
                explanation_summary=(
                    "Clinical engine output failed validation."
                ),
                explanation_detail=(
                    "The assessment cannot be treated as completed "
                    "or saved until valid engine output is received."
                ),
            )

        department_result = recommend_department(
            clinical_presentation=assessment.get(
                "clinical_presentation"
            )
        )

        return {
            "evaluation_status": "completed",
            "is_complete": assessment.get("is_complete", True),
            "urgency_level": assessment["urgency_level"],
            "possible_conditions": assessment["possible_conditions"],
            "red_flags": assessment["red_flags"],
            "missing_information": assessment["missing_information"],
            "requires_clinician_review": True,
            "department_recommendation": {
                "status": department_result["recommendation_status"],
                "department": department_result["department"],
                "speciality": department_result["speciality"],
                "requires_clinician_review": True,
                "reason": department_result["reason"],
            },
            "explanation": assessment["explanation"],
            "evaluated_at": evaluated_at,
        }

    explanation = assessment.get("explanation", {})

    if not isinstance(explanation, dict):
        explanation = {}

    return _pending_result(
        evaluation_status=evaluation_status,
        evaluated_at=evaluated_at,
        missing_information=assessment.get(
            "missing_information", []
        ),
        explanation_summary=explanation.get(
            "summary",
            "Clinical classification is pending.",
        ),
        explanation_detail=explanation.get(
            "clinical_rule_explanation",
            "No approved clinical engine output is available.",
        ),
        is_complete=assessment.get("is_complete", False),
    )
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
