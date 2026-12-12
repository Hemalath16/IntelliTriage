
"""
IntelliTriage Department Recommendation Service.

Provides department and speciality recommendations
using an explicitly supplied, clinically approved mapping.

This service does not diagnose patients or determine urgency.
No default clinical mappings are invented.
"""


def normalize_presentation(value):
    """Normalize a clinical presentation for mapping lookup."""

    if not isinstance(value, str):
        return None

    normalized = value.strip().lower()

    return normalized if normalized else None


def validate_department_mapping(approved_mapping):
    """
    Validate the supplied, clinically approved mapping.

    Expected format:

    {
        "approved_presentation_key": {
            "department": "Approved department",
            "speciality": "Approved speciality"
        }
    }
    """

    errors = []

    if not isinstance(approved_mapping, dict):
        return {
            "is_valid": False,
            "errors": ["Approved mapping must be a dictionary."]
        }

    for presentation, recommendation in approved_mapping.items():

        if not isinstance(presentation, str) or not presentation.strip():
            errors.append("Mapping keys must be non-empty text.")
            continue

        if not isinstance(recommendation, dict):
            errors.append(
                f"Mapping for {presentation} must be an object."
            )
            continue

        department = recommendation.get("department")
        speciality = recommendation.get("speciality")

        if not isinstance(department, str) or not department.strip():
            errors.append(
                f"Mapping for {presentation} requires a department."
            )

        if not isinstance(speciality, str) or not speciality.strip():
            errors.append(
                f"Mapping for {presentation} requires a speciality."
            )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors
    }


def recommend_department(
    clinical_presentation,
    approved_mapping=None
):
    """
    Recommend a department and speciality only when an
    approved mapping exists.

    Otherwise, return a pending-review result.
    """

    presentation = normalize_presentation(
        clinical_presentation
    )

    if presentation is None:
        return {
            "recommendation_status": "incomplete",
            "department": None,
            "speciality": None,
            "requires_clinician_review": True,
            "reason": "A valid clinical presentation is required."
        }

    if approved_mapping is None:
        return {
            "recommendation_status": "awaiting_clinical_approval",
            "department": None,
            "speciality": None,
            "requires_clinician_review": True,
            "reason": (
                "No clinically approved department mapping "
                "has been supplied."
            )
        }

    validation = validate_department_mapping(approved_mapping)

    if not validation["is_valid"]:
        return {
            "recommendation_status": "invalid_mapping",
            "department": None,
            "speciality": None,
            "requires_clinician_review": True,
            "reason": "; ".join(validation["errors"])
        }

    normalized_mapping = {
        key.strip().lower(): value
        for key, value in approved_mapping.items()
    }

    recommendation = normalized_mapping.get(presentation)

    if recommendation is None:
        return {
            "recommendation_status": "no_approved_mapping",
            "department": None,
            "speciality": None,
            "requires_clinician_review": True,
            "reason": (
                "No approved department recommendation exists "
                "for this clinical presentation."
            )
        }

    return {
        "recommendation_status": "recommended",
        "department": recommendation["department"].strip(),
        "speciality": recommendation["speciality"].strip(),
        "requires_clinician_review": True,
        "reason": (
            "Recommendation retrieved from the supplied "
            "approved clinical mapping. Clinician review is required."
        )
    }
