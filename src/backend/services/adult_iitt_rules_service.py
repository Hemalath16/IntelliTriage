
"""
Adult WHO IITT rule evaluation.

IMPORTANT:
This is a framework for implementing clinically reviewed rules.
It does not yet make an automated clinical classification.
"""

def evaluate_adult_iitt_rules(clinical_observations):
    """
    Evaluate adult IITT observations.

    Returns a provisional result until all criteria
    have been verified and approved by a clinical supervisor.
    """

    if not isinstance(clinical_observations, dict):
        return {
            "category": None,
            "urgency_level": None,
            "evaluation_status": "incomplete",
            "requires_clinician_review": True,
            "reason": "Clinical observations must be provided."
        }

    return {
        "category": None,
        "urgency_level": None,
        "evaluation_status": "awaiting_clinical_approval",
        "requires_clinician_review": True,
        "reason": (
            "WHO adult IITT clinical criteria require "
            "verification and supervisor approval before "
            "automated classification."
        )
    }
