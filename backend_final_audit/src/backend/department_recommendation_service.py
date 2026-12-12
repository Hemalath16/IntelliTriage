
"""
Department and speciality recommendation service.

This service prepares recommendation output.
Clinical department mappings must be verified and approved
before automated recommendations are enabled.
"""


def recommend_department(
    symptoms,
    triage_category=None,
    approved_mapping=None
):
    """
    Return a department recommendation only when an
    approved clinical mapping is supplied.
    """

    if not isinstance(symptoms, list) or not symptoms:
        return {
            "department": None,
            "speciality": None,
            "recommendation_status": "incomplete",
            "requires_clinician_review": True,
            "reason": "Valid symptom information is required."
        }

    if triage_category not in ["RED", "YELLOW", "GREEN"]:
        return {
            "department": None,
            "speciality": None,
            "recommendation_status": "awaiting_triage",
            "requires_clinician_review": True,
            "reason": "An approved triage category is required."
        }

    if not isinstance(approved_mapping, dict):
        return {
            "department": None,
            "speciality": None,
            "recommendation_status": "awaiting_clinical_approval",
            "requires_clinician_review": True,
            "reason": (
                "Department and speciality mappings "
                "require clinical approval."
            )
        }

    mapping = approved_mapping.get(triage_category)

    if not isinstance(mapping, dict):
        return {
            "department": None,
            "speciality": None,
            "recommendation_status": "mapping_unavailable",
            "requires_clinician_review": True,
            "reason": "No approved mapping is available."
        }

    department = mapping.get("department")
    speciality = mapping.get("speciality")

    if not department or not speciality:
        return {
            "department": None,
            "speciality": None,
            "recommendation_status": "mapping_incomplete",
            "requires_clinician_review": True,
            "reason": "The approved mapping is incomplete."
        }

    return {
        "department": department,
        "speciality": speciality,
        "recommendation_status": "completed",
        "requires_clinician_review": True,
        "reason": "Recommendation generated from an approved mapping."
    }
