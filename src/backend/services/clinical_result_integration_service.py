
"""
IntelliTriage Clinical Result Integration Service.

Combines the existing triage result with:
1. Clinical rule explanation.
2. Rule traceability.
3. Clinical review metadata.

This service does not execute clinical rules.
It does not assign a final triage category or urgency.

It preserves the original triage result and does not modify
the input dictionary.
"""

from copy import deepcopy

from services.clinical_rule_explanation_service import (
    build_rule_traceability,
    generate_clinical_rule_explanation,
)


def integrate_clinical_review_result(triage_result):
    """
    Attach explanation and traceability information to a triage result.

    Returns:
        {
            "is_valid": bool,
            "error": str or None,
            "triage_result": dict or None
        }

    Draft-only safety:
        - No final category.
        - No final urgency.
        - No automated clinical approval.
        - Clinician review remains required.
    """

    if not isinstance(triage_result, dict):
        return {
            "is_valid": False,
            "error": "Triage result must be a dictionary.",
            "triage_result": None,
        }

    review = triage_result.get("clinical_rule_review")

    is_draft_review = isinstance(review, dict)

    # Prevent accidental mixing of draft candidate matches
    # with a final automated classification.
    if is_draft_review:
        if triage_result.get("urgency_level") is not None:
            return {
                "is_valid": False,
                "error": (
                    "Draft-only clinical review cannot contain "
                    "a final urgency level."
                ),
                "triage_result": None,
            }

        if triage_result.get("category") is not None:
            return {
                "is_valid": False,
                "error": (
                    "Draft-only clinical review cannot contain "
                    "a final triage category."
                ),
                "triage_result": None,
            }

        if triage_result.get("red_flags"):
            return {
                "is_valid": False,
                "error": (
                    "Draft candidate matches must not be placed "
                    "in the final red_flags field."
                ),
                "triage_result": None,
            }

    # Generate the two supporting outputs.
    traceability = build_rule_traceability(triage_result)

    if not traceability.get("is_valid"):
        return {
            "is_valid": False,
            "error": traceability.get(
                "error",
                "Rule traceability generation failed.",
            ),
            "triage_result": None,
        }

    explanation = generate_clinical_rule_explanation(
        triage_result
    )

    if not explanation.get("is_valid"):
        return {
            "is_valid": False,
            "error": explanation.get(
                "error",
                "Clinical explanation generation failed.",
            ),
            "triage_result": None,
        }

    # Copy the original result so the original object is not changed.
    integrated_result = deepcopy(triage_result)

    integrated_result["clinical_explanation"] = explanation

    integrated_result["rule_traceability"] = traceability

    if is_draft_review:
        integrated_result["clinical_review_metadata"] = {
            "review_mode": review.get(
                "mode",
                "draft_shadow_only",
            ),
            "ruleset_version": review.get("ruleset_version"),
            "clinical_approval_status": review.get(
                "clinical_approval_status",
                "PENDING",
            ),
            "classification_enabled": False,
            "approved_for_automated_use": False,
            "requires_clinician_review": True,
        }

    return {
        "is_valid": True,
        "error": None,
        "triage_result": integrated_result,
    }
