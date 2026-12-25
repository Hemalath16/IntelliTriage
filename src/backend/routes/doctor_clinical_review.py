
from flask import Blueprint, jsonify
from uuid import UUID

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.triage_result_visibility_service import (
    prepare_triage_result_for_display,
)


doctor_clinical_review_bp = Blueprint("doctor_clinical_review", __name__)


def _valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _doctor_context():
    user, error = verify_user()

    if error:
        return None, None, (
            jsonify({"error": error}),
            401
        )

    try:
        client = get_admin_client()

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        role = (role_result.data or {}).get("role")

        if role != "doctor":
            return None, None, (
                jsonify({"error": "Only doctors can access this clinical review"}),
                403
            )

        profile_result = (
            client.table("staff_profiles")
            .select("approval_status, role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        profile = profile_result.data or {}

        if (
            profile.get("approval_status") != "approved"
            or profile.get("role") != "doctor"
        ):
            return None, None, (
                jsonify({"error": "An approved doctor profile is required"}),
                403
            )

        return user, client, None

    except Exception as exc:
        print("DOCTOR CLINICAL AUTH ERROR:", repr(exc))

        return None, None, (
            jsonify({"error": "Unable to verify doctor permissions"}),
            500
        )


@doctor_clinical_review_bp.get(
    "/api/doctor/assignments/<assignment_id>/clinical-record"
)
def get_assigned_clinical_record(assignment_id):

    user, client, failure = _doctor_context()

    if failure:
        return failure

    assignment_id = _valid_uuid(assignment_id)

    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    try:
        # Only the doctor assigned to this referral can access it.
        assignment_result = (
            client.table("doctor_assignments")
            .select("*")
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        assignment = assignment_result.data

        if not assignment:
            return jsonify({
                "error": "Assignment not found or not assigned to this doctor"
            }), 404

        if assignment.get("assignment_status") not in {
            "ACCEPTED",
            "COMPLETED"
        }:
            return jsonify({
                "error": "Accept the assignment before accessing this clinical record",
                "assignment_status": assignment.get("assignment_status")
            }), 409

        patient_id = assignment.get("patient_id")
        visit_id = assignment.get("visit_id")
        assessment_id = assignment.get("assessment_id")
        assessment_session_id = assignment.get("assessment_session_id")
        prediction = None
        prediction_status = "NOT_LINKED"

        prediction_id = assignment.get("prediction_result_id")
        if prediction_id:
            prediction_result = (
                client.table("disease_prediction_demo_results")
                .select(
                    "id, patient_id, visit_id, model_version, feature_schema_version, "
                    "prediction_output, input_features, input_snapshot, "
                    "input_snapshot_version, mode, score_type, created_at"
                )
                .eq("id", str(prediction_id))
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
            )
            if assessment_session_id:
                prediction_result = prediction_result.eq(
                    "assessment_session_id", assessment_session_id
                )
            prediction_result = prediction_result.limit(1).execute()
            prediction_rows = prediction_result.data
            prediction = prediction_rows[0] if prediction_rows else None
            prediction_status = "AVAILABLE" if prediction else "LINKED_RECORD_MISSING"

        # Patient information
        patient_result = (
            client.table("patients")
            .select(
                "id, patient_code, first_name, last_name, "
                "date_of_birth, gender, phone, email, address, created_by"
            )
            .eq("id", patient_id)
            .maybe_single()
            .execute()
        )

        patient = patient_result.data

        if not patient:
            return jsonify({"error": "Assigned patient was not found"}), 404

        # Verify the visit belongs to the assigned patient.
        visit_result = (
            client.table("visits")
            .select("id, patient_id, chief_complaint, visit_type, pregnancy_status, pregnancy_evidence_source, created_at")
            .eq("id", visit_id)
            .eq("patient_id", patient_id)
            .maybe_single()
            .execute()
        )

        visit = visit_result.data

        if not visit:
            return jsonify({
                "error": "The assigned visit does not belong to this patient"
            }), 409

        # Session-scoped records are only loaded when the assignment carries
        # an explicit session link. Legacy assignments with no session remain
        # readable, but visit-level rows are never guessed into that session.
        assessment_session = None
        symptoms = []
        vital_records = []
        if assessment_session_id:
            session_result = (
                client.table("assessment_sessions")
                .select("id, patient_id, visit_id")
                .eq("id", assessment_session_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                .limit(1)
                .execute()
            )
            session_rows = session_result.data or []
            assessment_session = session_rows[0] if session_rows else None
            if not assessment_session:
                return jsonify({
                    "error": "The assignment assessment session does not match the assigned patient and visit"
                }), 409

            symptoms_result = (
                client.table("patient_symptoms")
                .select("symptom_name, description, duration, severity")
                .eq("visit_id", visit_id)
                .eq("assessment_session_id", assessment_session_id)
                .execute()
            )
            symptoms = symptoms_result.data or []

            # Select the latest vital only inside the assigned session.
            vitals_result = (
                client.table("vital_signs")
                .select("*")
                .eq("visit_id", visit_id)
                .eq("assessment_session_id", assessment_session_id)
                .order("recorded_at", desc=True)
                .limit(1)
                .execute()
            )
            vital_records = vitals_result.data or []

        vital_signs = (
            vital_records[0]
            if vital_records
            else None
        )

        # Clinical observations use the assessment-session ID. The separate
        # assessment_id refers to a saved triage result when one exists.
        observations = []

        observation_session_id = assessment_session_id or assessment_id
        if observation_session_id:
            observation_result = (
                client.table("clinical_observations")
                .select(
                    "observation_id, visit_id, assessment_id, "
                    "observation_code, observation_name, value_type, "
                    "status, boolean_value, numeric_value, text_value, "
                    "unit, notes, recorded_at, recorded_by"
                )
                .eq("visit_id", visit_id)
                .eq("assessment_id", observation_session_id)
                .order("recorded_at", desc=True)
                .execute()
            )

            observations = observation_result.data or []

        # A saved AI assessment is optional because the current
        # evaluator can remain in draft/shadow mode.
        triage_assessment = None

        if assessment_id:
            saved_assessment_result = (
                client.table("triage_assessments")
                .select("*")
                .eq("id", assessment_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                # The Supabase client's maybe_single() can return None (rather
                # than an empty response with data=None) when no row matches.
                # This record is optional, so use a list response and unwrap it.
                .limit(1)
                .execute()
            )

            saved_assessments = saved_assessment_result.data
            triage_assessment = saved_assessments[0] if saved_assessments else None
            triage_assessment = prepare_triage_result_for_display(
                triage_assessment
            )

        # Patient medical history is scoped to the assigned patient only.
        # These columns are used by the existing clinical_records.py API.
        medical_history_result = (
            client.table("medical_history")
            .select(
                "id, patient_id, condition_name, description, "
                "diagnosed_date, status, recorded_by, created_at"
            )
            .eq("patient_id", patient_id)
            .order("created_at", desc=True)
            .execute()
        )
        medical_history = medical_history_result.data or []

        # Feedback history is read from the existing triage urgency table.
        feedback_history = []
        feedback_history_status = "NOT_APPLICABLE"
        optional_warnings = []

        if assessment_id:
            try:
                history_result = (
                    client.table("doctor_feedback_history")
                    .select(
                        "id, assessment_id, doctor_id, "
                        "doctor_feedback, corrected_urgency, "
                        "correction_reason, reviewed_at"
                    )
                    .eq("assessment_id", assessment_id)
                    .eq("doctor_id", str(user.id))
                    .order("reviewed_at", desc=True)
                    .execute()
                )
                feedback_history = history_result.data or []
                if feedback_history:
                    doctor_profile_rows = (
                        client.table("staff_profiles")
                        .select("full_name")
                        .eq("user_id", str(user.id))
                        .eq("role", "doctor")
                        .limit(1)
                        .execute()
                        .data
                        or []
                    )
                    doctor_name = (
                        doctor_profile_rows[0].get("full_name")
                        if doctor_profile_rows
                        else None
                    ) or "Assigned doctor"
                    for item in feedback_history:
                        item["doctor_name"] = doctor_name
                feedback_history_status = "AVAILABLE"
            except Exception as history_error:
                # Prior triage feedback is optional context. A missing SELECT
                # grant on this legacy table must not hide the assigned patient,
                # visit, observations, or separate research prediction.
                print("DOCTOR OPTIONAL FEEDBACK HISTORY UNAVAILABLE:", repr(history_error))
                feedback_history_status = "UNAVAILABLE"
                optional_warnings.append(
                    "Earlier clinical triage feedback history could not be loaded. "
                    "This does not prevent the assigned patient, visit, symptoms, vitals, or observations from loading."
                )

        return jsonify({
            "assignment": assignment,
            "patient": patient,
            "visit": visit,
            "prediction": prediction,
            "prediction_status": prediction_status,
            "symptoms": symptoms,
            "vital_signs": vital_signs,
            "assessment_session_id": assessment_session_id,
            "symptoms_status": (
                "UNSCOPED_LEGACY_ASSIGNMENT" if not assessment_session_id
                else "AVAILABLE" if symptoms else "NOT_RECORDED"
            ),
            "vital_signs_status": (
                "UNSCOPED_LEGACY_ASSIGNMENT" if not assessment_session_id
                else "AVAILABLE" if vital_signs else "NOT_RECORDED"
            ),
            "assessment_id": assessment_id,
            "clinical_observations": observations,
            "triage_assessment": triage_assessment,
            "triage_assessment_status": (
                "AVAILABLE" if triage_assessment is not None else "NOT_SAVED"
            ),
            "medical_history": medical_history,
            "feedback_history": feedback_history,
            "feedback_history_status": feedback_history_status,
            "optional_warnings": optional_warnings,
            "ai_assessment_saved": triage_assessment is not None,
            "message": (
                "Saved clinical assessment retrieved"
                if triage_assessment
                else "Clinical observations retrieved. No saved AI assessment is available for this session."
            )
        }), 200

    except Exception as exc:
        print("DOCTOR CLINICAL RECORD ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve the assigned clinical record"
        }), 500
