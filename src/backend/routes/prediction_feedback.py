"""Doctor-confirmed feedback endpoint for the offline ML learning pipeline.

This endpoint stores a clinician-confirmed diagnosis alongside the prediction
feedback. It does not retrain or change the live model.
"""
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user


prediction_feedback_bp = Blueprint("prediction_feedback", __name__)


def _valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _approved_doctor_context():
    user, error = verify_user()
    if error:
        return None, None, (jsonify({"error": error}), 401)

    try:
        admin = get_admin_client()

        role_result = (
            admin.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
        )
        roles = role_result.data or []
        if not roles or str(roles[0].get("role", "")).lower() != "doctor":
            return None, None, (
                jsonify({"error": "Only doctors can submit prediction feedback"}),
                403,
            )

        profile_result = (
            admin.table("staff_profiles")
            .select("approval_status, role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
        )
        profiles = profile_result.data or []
        profile = profiles[0] if profiles else {}

        if (
            str(profile.get("approval_status", "")).lower() != "approved"
            or str(profile.get("role", "")).lower() != "doctor"
        ):
            return None, None, (
                jsonify({"error": "An approved doctor profile is required"}),
                403,
            )

        return user, admin, None

    except Exception as exc:
        print("PREDICTION FEEDBACK AUTH ERROR:", repr(exc))
        return None, None, (
            jsonify({"error": "Unable to verify doctor permissions"}),
            500,
        )


@prediction_feedback_bp.post(
    "/api/ml-demo/predictions/<prediction_id>/feedback-reviewed"
)
def save_reviewed_prediction_feedback(prediction_id):
    user, admin, failure = _approved_doctor_context()
    if failure:
        return failure

    prediction_id = _valid_uuid(prediction_id)
    if not prediction_id:
        return jsonify({"error": "Invalid prediction ID"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    assignment_id = _valid_uuid(data.get("assignment_id"))
    feedback_status = str(data.get("feedback_status", "")).strip().upper()
    confirmed_diagnosis = data.get("confirmed_diagnosis")
    feedback_notes = data.get("feedback_notes")

    if not assignment_id:
        return jsonify({"error": "Valid assignment_id is required"}), 400

    if feedback_status not in {"CORRECT", "PARTIALLY_CORRECT", "INCORRECT"}:
        return jsonify({
            "error": "feedback_status must be CORRECT, PARTIALLY_CORRECT or INCORRECT"
        }), 400

    if not isinstance(confirmed_diagnosis, str) or not confirmed_diagnosis.strip():
        return jsonify({
            "error": "A clinician-confirmed diagnosis is required for both agreement and disagreement"
        }), 400

    confirmed_diagnosis = confirmed_diagnosis.strip()
    if len(confirmed_diagnosis) > 250:
        return jsonify({"error": "Confirmed diagnosis must not exceed 250 characters"}), 400

    if feedback_notes is not None and not isinstance(feedback_notes, str):
        return jsonify({"error": "feedback_notes must be text"}), 400

    if feedback_status in {"PARTIALLY_CORRECT", "INCORRECT"} and not str(feedback_notes or "").strip():
        return jsonify({"error": "Correction comments are required for partial or incorrect feedback"}), 400

    if feedback_notes and len(feedback_notes) > 2000:
        return jsonify({"error": "Feedback comments must not exceed 2000 characters"}), 400

    try:
        assignment_result = (
            admin.table("doctor_assignments")
            .select("id, patient_id, visit_id, assessment_session_id, prediction_result_id, doctor_user_id, assignment_status")
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .limit(1)
            .execute()
        )
        assignment_rows = assignment_result.data or []
        if not assignment_rows:
            return jsonify({"error": "Assignment not found for this doctor"}), 404

        assignment = assignment_rows[0]
        if assignment.get("assignment_status") not in {"ACCEPTED", "COMPLETED"}:
            return jsonify({"error": "Accept the assignment before submitting prediction feedback"}), 409
        if str(assignment.get("prediction_result_id") or "") != prediction_id:
            return jsonify({"error": "Feedback must reference the exact prediction linked to this assignment."}), 409

        prediction_result = (
            admin.table("disease_prediction_demo_results")
            .select("id, patient_id, visit_id, assessment_session_id, model_version")
            .eq("id", prediction_id)
            .limit(1)
            .execute()
        )
        prediction_rows = prediction_result.data or []
        if not prediction_rows:
            return jsonify({"error": "Prediction result not found"}), 404

        prediction = prediction_rows[0]
        if (
            str(prediction.get("patient_id")) != str(assignment.get("patient_id"))
            or str(prediction.get("visit_id")) != str(assignment.get("visit_id"))
        ):
            return jsonify({"error": "Prediction does not belong to this assigned patient visit"}), 403
        assignment_session_id = assignment.get("assessment_session_id")
        if assignment_session_id and str(prediction.get("assessment_session_id") or "") != str(assignment_session_id):
            return jsonify({"error": "Prediction does not belong to the assessment session linked to this assignment"}), 409

        saved_result = (
            admin.table("disease_prediction_feedback")
            .insert({
                "prediction_result_id": prediction_id,
                "patient_id": str(assignment["patient_id"]),
                "visit_id": str(assignment["visit_id"]),
                "assignment_id": assignment_id,
                "doctor_user_id": str(user.id),
                "model_version": prediction.get("model_version"),
                "feedback_status": feedback_status,
                "confirmed_diagnosis": confirmed_diagnosis,
                "feedback_notes": feedback_notes.strip() if feedback_notes else None,
            })
            .execute()
        )
        saved_rows = saved_result.data or []
        if not saved_rows:
            raise RuntimeError("Feedback insert did not return a saved record")

        return jsonify({
            "message": "Doctor-confirmed prediction feedback saved for offline model review",
            "feedback": saved_rows[0],
            "training_status": "STORED_NOT_TRAINED",
            "notice": "This feedback is not applied to the live model. It can be exported for reviewed candidate-model training.",
        }), 201

    except Exception as exc:
        print("SAVE REVIEWED PREDICTION FEEDBACK ERROR:", repr(exc))
        return jsonify({"error": "Unable to save doctor-confirmed prediction feedback"}), 500
