
"""
IntelliTriage Clinical Department Integration Service.

Connects the approved department mapping registry to an
existing clinical assessment result.

No department or speciality is invented.
No clinical presentation is inferred from symptoms.
All recommendations require clinician review.

This service does not assign triage category or urgency.
"""

from copy import deepcopy

from services.department_mapping_registry_service import (
    recommend_department_from_registry,
)


def integrate_department_recommendation(
    clinical_result,
    clinical_presentation,
    registry_entries,
):
    """
    Attach a registry-based department recommendation.

    clinical_presentation must be explicitly supplied.
    It is never derived from symptoms or draft candidate matches.

    registry_entries must contain the department registry records.
    Only records accepted by the registry service can produce a
    recommendation.
    """

    if not isinstance(clinical_result, dict):
        return {
            "is_valid": False,
            "error": "Clinical result must be a dictionary.",
            "triage_result": None,
        }

    if not isinstance(registry_entries, list):
        return {
            "is_valid": False,
            "error": "Department registry entries must be a list.",
            "triage_result": None,
        }

    # Do not infer a clinical presentation from symptoms,
    # candidate matches, or other assessment fields.
    if (
        not isinstance(clinical_presentation, str)
        or not clinical_presentation.strip()
    ):
        recommendation = {
            "recommendation_status": "incomplete",
            "department": None,
            "speciality": None,
            "requires_clinician_review": True,
            "reason": (
                "An explicitly supplied clinical presentation "
                "is required. No presentation was inferred."
            ),
            "approval_evidence_status": "NOT_AVAILABLE",
        }

    else:
        registry_result = recommend_department_from_registry(
            clinical_presentation=clinical_presentation,
            registry_entries=registry_entries,
        )

        if not isinstance(registry_result, dict):
            return {
                "is_valid": False,
                "error": (
                    "Department registry returned an invalid response."
                ),
                "triage_result": None,
            }

        status = registry_result.get("recommendation_status")

        if not isinstance(status, str) or not status.strip():
            return {
                "is_valid": False,
                "error": (
                    "Department registry response has no "
                    "recommendation status."
                ),
                "triage_result": None,
            }

        department = registry_result.get("department")
        speciality = registry_result.get("speciality")

        # A recommendation is valid only when both output fields
        # are present. Do not expose partial recommendations.
        if status == "recommended":
            if (
                not isinstance(department, str)
                or not department.strip()
                or not isinstance(speciality, str)
                or not speciality.strip()
            ):
                return {
                    "is_valid": False,
                    "error": (
                        "Registry marked a recommendation as approved "
                        "but department or speciality is missing."
                    ),
                    "triage_result": None,
                }

            approval_evidence_status = (
                "RECORDED_NOT_AUTHENTICATED"
            )

        else:
            department = None
            speciality = None
            approval_evidence_status = "NOT_AVAILABLE"

        recommendation = {
            "recommendation_status": status,
            "department": department,
            "speciality": speciality,
            "requires_clinician_review": True,
            "reason": registry_result.get(
                "reason",
                "Department recommendation requires clinician review.",
            ),
            "approval_evidence_status": approval_evidence_status,
        }

        # Preserve registry review information when supplied.
        for field in (
            "registry_validation",
            "approved_mapping_count",
            "registry_review_status",
        ):
            if field in registry_result:
                recommendation[field] = deepcopy(
                    registry_result[field]
                )

    integrated_result = deepcopy(clinical_result)

    integrated_result["department_recommendation"] = recommendation

    # Department recommendations must never change clinical urgency.
    if "urgency_level" in clinical_result:
        integrated_result["urgency_level"] = (
            clinical_result["urgency_level"]
        )

    if "category" in clinical_result:
        integrated_result["category"] = clinical_result["category"]

    integrated_result["requires_clinician_review"] = True

    return {
        "is_valid": True,
        "error": None,
        "triage_result": integrated_result,
    }
