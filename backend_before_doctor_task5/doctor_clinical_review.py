from flask import Blueprint, jsonify
from uuid import UUID

from config.supabase_client import get_admin_client
from services.auth_service import verify_user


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
                jsonify({
                    "error": "Only doctors can access this clinical review"
                }),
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
                jsonify({
                    "error": "An approved doctor profile is required"
                }),
                403
            )

        return user, client, None

    except Exception as exc:
        print("DOCTOR CLINICAL AUTH ERROR:", repr(exc))

        return None, None, (
            jsonify({
                "error": "Unable to verify doctor permissions"
            }),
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
        # Only the assigned doctor can access this assignment.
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

        # Keep REQUESTED and ACCEPTED available for clinical review.
        if assignment.get("assignment_status") not in {
            "REQUESTED",
            "ACCEPTED"
        }:
            return jsonify({
                "error": "This assignment is no longer available for clinical review",
                "assignment_status": assignment.get("assignment_status")
            }), 409

        patient_id = str(assignment.get("patient_id"))
        visit_id = str(assignment.get("visit_id"))
        assessment_id = assignment.get("assessment_id")

        # Patient contact and registration fields are confirmed in
        # the existing patients.py registration endpoint.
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
            return jsonify({
                "error": "Assigned patient was not found"
            }), 404

        # Ensure the visit belongs to the assigned patient.
        visit_result = (
            client.table("visits")
            .select(
                "id, patient_id, chief_complaint, visit_type, "
                "pregnancy_status, pregnancy_evidence_source, created_at"
            )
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

        # Symptoms recorded for this visit.
        symptoms_result = (
            client.table("patient_symptoms")
            .select(
                "symptom_name, description, duration, severity"
            )
            .eq("visit_id", visit_id)
            .execute()
        )

        symptoms = symptoms_result.data or []

        # Latest saved vital-sign record.
        vitals_result = (
            client.table("vital_signs")
            .select("*")
            .eq("visit_id", visit_id)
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

        # Observations belong to this exact assessment session.
        observations = []

        if assessment_id:
            observation_result = (
                client.table("clinical_observations")
                .select(
                    "observation_id, visit_id, assessment_id, "
                    "observation_code, observation_name, value_type, "
                    "status, boolean_value, numeric_value, text_value, "
                    "unit, notes, recorded_at, recorded_by"
                )
                .eq("visit_id", visit_id)
                .eq("assessment_id", str(assessment_id))
                .order("recorded_at", desc=True)
                .execute()
            )

            observations = observation_result.data or []

        # Retrieve the saved triage assessment, if available.
        triage_assessment = None

        if assessment_id:
            saved_assessment_result = (
                client.table("triage_assessments")
                .select("*")
                .eq("id", str(assessment_id))
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                .maybe_single()
                .execute()
            )

            triage_assessment = saved_assessment_result.data

        # Medical history is patient-scoped.
        # These columns are supported by the existing clinical_records.py
        # medical-history insert and retrieval routes.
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

        # This is triage urgency feedback history.
        # Disease prediction feedback remains in its separate table.
        feedback_history = []

        if assessment_id:
            history_result = (
                client.table("doctor_feedback_history")
                .select(
                    "id, assessment_id, doctor_id, "
                    "doctor_feedback, corrected_urgency, "
                    "correction_reason, reviewed_at"
                )
                .eq("assessment_id", str(assessment_id))
                .order("reviewed_at", desc=True)
                .execute()
            )

            feedback_history = history_result.data or []

        return jsonify({
            "assignment": assignment,
            "patient": patient,
            "visit": visit,
            "symptoms": symptoms,
            "vital_signs": vital_signs,
            "assessment_id": assessment_id,
            "clinical_observations": observations,
            "triage_assessment": triage_assessment,
            "medical_history": medical_history,
            "feedback_history": feedback_history,
            "ai_assessment_saved": triage_assessment is not None,
            "message": (
                "Saved clinical assessment retrieved"
                if triage_assessment
                else (
                    "Clinical observations retrieved. "
                    "No saved AI assessment is available for this session."
                )
            )
        }), 200

    except Exception as exc:
        print("DOCTOR CLINICAL RECORD ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve the assigned clinical record"
        }), 500