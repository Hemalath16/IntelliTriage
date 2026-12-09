
"""
IntelliTriage Nurse Feedback Clinical Review Service.

Validates and structures nurse feedback for clinical review.

This is a Member 3 service-layer component. It does not create
an API endpoint, database table, or authentication mechanism.

Feedback cannot automatically alter triage classification.
"""

from datetime import datetime


VALID_FEEDBACK_TYPES = {
    "MISSING_OBSERVATION",
    "OBSERVATION_REASSESSMENT",
    "CONFLICTING_OBSERVATION",
    "CANDIDATE_RULE_CONCERN",
    "DEPARTMENT_RECOMMENDATION_CONCERN",
    "WORKFLOW_ISSUE",
    "OTHER",
}

VALID_REVIEW_STATUSES = {
    "UNDER_REVIEW",
    "ACTIONED",
    "NOT_ACTIONABLE",
}


def _valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )

    except (ValueError, OverflowError):
        return False


def validate_nurse_feedback(feedback):
    """Validate one nurse feedback record."""

    if not isinstance(feedback, dict):
        return {
            "is_valid": False,
            "errors": ["Nurse feedback must be an object."],
            "feedback": None,
        }

    errors = []

    required_fields = [
        "visit_id",
        "assessment_id",
        "nurse_id",
        "feedback_type",
        "feedback_text",
        "submitted_at",
    ]

    for field in required_fields:
        value = feedback.get(field)

        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} is required.")

    feedback_type = feedback.get("feedback_type")

    if isinstance(feedback_type, str):
        feedback_type = feedback_type.strip().upper()

        if feedback_type not in VALID_FEEDBACK_TYPES:
            errors.append("Feedback type is not supported.")

    if not _valid_timestamp(feedback.get("submitted_at")):
        errors.append(
            "submitted_at must be a timezone-aware ISO 8601 timestamp."
        )

    for field in ("observation_code", "rule_id"):
        value = feedback.get(field)

        if value is not None and not isinstance(value, str):
            errors.append(f"{field} must be text when supplied.")

    if errors:
        return {
            "is_valid": False,
            "errors": errors,
            "feedback": None,
        }

    normalized = dict(feedback)

    normalized["feedback_type"] = feedback_type
    normalized["visit_id"] = feedback["visit_id"].strip()
    normalized["assessment_id"] = feedback["assessment_id"].strip()
    normalized["nurse_id"] = feedback["nurse_id"].strip()
    normalized["feedback_text"] = feedback["feedback_text"].strip()
    normalized["submitted_at"] = feedback["submitted_at"].strip()

    if isinstance(normalized.get("observation_code"), str):
        normalized["observation_code"] = (
            normalized["observation_code"].strip().lower()
        )

    if isinstance(normalized.get("rule_id"), str):
        normalized["rule_id"] = normalized["rule_id"].strip()

    return {
        "is_valid": True,
        "errors": [],
        "feedback": normalized,
    }


def review_nurse_feedback(feedback, review_decision):
    """
    Validate feedback and attach a human review decision.

    review_decision fields:
        status: UNDER_REVIEW, ACTIONED, NOT_ACTIONABLE
        reviewer_id
        reviewer_role
        reviewed_at
        resolution_note

    This service does not authenticate the reviewer.
    Authorization must be handled by the backend.
    """

    feedback_result = validate_nurse_feedback(feedback)

    if not feedback_result["is_valid"]:
        return {
            "is_valid": False,
            "errors": feedback_result["errors"],
            "feedback_review": None,
        }

    if not isinstance(review_decision, dict):
        return {
            "is_valid": False,
            "errors": ["Review decision must be an object."],
            "feedback_review": None,
        }

    errors = []

    status = review_decision.get("status")

    if not isinstance(status, str):
        errors.append("Review status is required.")
        normalized_status = None
    else:
        normalized_status = status.strip().upper()

        if normalized_status not in VALID_REVIEW_STATUSES:
            errors.append("Review status is not supported.")

    for field in ("reviewer_id", "reviewer_role"):
        value = review_decision.get(field)

        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} is required.")

    reviewed_at = review_decision.get("reviewed_at")

    if not _valid_timestamp(reviewed_at):
        errors.append(
            "reviewed_at must be a timezone-aware ISO 8601 timestamp."
        )

    resolution_note = review_decision.get("resolution_note")

    if normalized_status in {"ACTIONED", "NOT_ACTIONABLE"}:
        if (
            not isinstance(resolution_note, str)
            or not resolution_note.strip()
        ):
            errors.append(
                "A resolution_note is required for a completed review."
            )

    if errors:
        return {
            "is_valid": False,
            "errors": errors,
            "feedback_review": None,
        }

    return {
        "is_valid": True,
        "errors": [],
        "feedback_review": {
            "feedback": feedback_result["feedback"],
            "review": {
                "status": normalized_status,
                "reviewer_id": review_decision["reviewer_id"].strip(),
                "reviewer_role": review_decision["reviewer_role"].strip(),
                "reviewed_at": reviewed_at.strip(),
                "resolution_note": (
                    resolution_note.strip()
                    if isinstance(resolution_note, str)
                    else None
                ),
            },
            "clinical_effect": {
                "classification_changed": False,
                "patient_record_modified": False,
                "requires_separate_authorized_action": True,
            },
        },
    }
