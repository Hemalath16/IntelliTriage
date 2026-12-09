
from datetime import date, datetime, timezone
from flask import Blueprint, request, jsonify
from uuid import UUID
import re

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client
from services.triage_engine_service import (
    run_triage_engine,
    validate_engine_output
)

triage_bp = Blueprint("triage", __name__)

ALLOWED_ROLES = ["nurse", "doctor"]


def calculate_age(date_of_birth):
    """
    Calculate age accurately from a date of birth.

    Supports Python date objects, datetime objects and ISO date strings.
    Returns None if the date is missing, invalid or in the future.
    """

    if not date_of_birth:
        return None

    try:
        if isinstance(date_of_birth, datetime):
            dob = date_of_birth.date()

        elif isinstance(date_of_birth, date):
            dob = date_of_birth

        elif isinstance(date_of_birth, str):
            dob = date.fromisoformat(date_of_birth.strip())

        else:
            return None

        today = date.today()

        if dob > today:
            return None

        age = today.year - dob.year

        if (today.month, today.day) < (dob.month, dob.day):
            age -= 1

        return age

    except (ValueError, TypeError):
        return None


def valid_uuid(value):
    try:
        UUID(str(value))
        return True
    except (ValueError, TypeError):
        return False


def normalize_symptom(value):
    if not isinstance(value, str):
        return ""

    return re.sub(r"\s+", " ", value.strip().casefold())


def deduplicate_symptoms(symptoms):
    unique_symptoms = []
    symptom_indexes = {}

    for symptom in symptoms:
        if not isinstance(symptom, dict):
            continue

        name = symptom.get("symptom_name")
        normalized_name = normalize_symptom(name)

        if not normalized_name:
            continue

        if normalized_name not in symptom_indexes:
            symptom_indexes[normalized_name] = len(unique_symptoms)
            unique_symptoms.append(dict(symptom))

        else:
            existing = unique_symptoms[symptom_indexes[normalized_name]]

            for field in ["description", "duration", "severity"]:
                if not existing.get(field) and symptom.get(field):
                    existing[field] = symptom[field]

    return unique_symptoms


def get_user_client(user):
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, None

    token = auth_header.split(" ", 1)[1]
    client = get_authenticated_client(token)

    role_result = (
        client.table("user_roles")
        .select("role")
        .eq("user_id", user.id)
        .single()
        .execute()
    )

    return client, role_result.data["role"]


def load_visit_assessment_records(client, patient_id, visit_id):
    patient_result = (
        client.table("patients")
        .select("id, date_of_birth, gender")
        .eq("id", patient_id)
        .single()
        .execute()
    )

    patient = dict(patient_result.data)

    # Calculate age from the stored date of birth.
    # Missing or invalid DOB produces None, never an invented age.
    patient["age"] = calculate_age(
        patient.get("date_of_birth")
    )

    visit_result = (
        client.table("visits")
        .select("id, patient_id")
        .eq("id", visit_id)
        .single()
        .execute()
    )

    if visit_result.data["patient_id"] != patient_id:
        raise ValueError("Visit does not belong to this patient")

    symptoms_result = (
        client.table("patient_symptoms")
        .select("symptom_name, description, duration, severity")
        .eq("visit_id", visit_id)
        .execute()
    )

    symptoms = deduplicate_symptoms(symptoms_result.data or [])

    vitals_result = (
        client.table("vital_signs")
        .select("*")
        .eq("visit_id", visit_id)
        .order("recorded_at", desc=True)
        .limit(1)
        .execute()
    )

    vital_records = vitals_result.data or []
    vital_signs = vital_records[0] if vital_records else {}

    return patient, symptoms, vital_signs


def evaluate_saved_visit(client, patient_id, visit_id):
    patient, symptoms, vital_signs = load_visit_assessment_records(
        client,
        patient_id,
        visit_id
    )

    # No verified clinical-observations database source exists yet.
    return run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        None
    )


# 1. Evaluate manually supplied assessment inputs
@triage_bp.route("/api/triage/evaluate", methods=["POST"])
def evaluate_triage():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        clinical_observations = data.get("clinical_observations")

        result = run_triage_engine(
            data.get("patient"),
            data.get("symptoms"),
            data.get("vital_signs"),
            clinical_observations
        )

        return jsonify({
            "message": "Triage assessment processed",
            "triage_result": result
        }), 200

    except Exception as error:
        print("TRIAGE EVALUATION ERROR:", repr(error))
        return jsonify({"error": "Unable to evaluate triage assessment"}), 500


# 2. Evaluate assessment using existing Supabase records
@triage_bp.route("/api/triage/evaluate-from-records", methods=["POST"])
def evaluate_from_records():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    patient_id = data.get("patient_id")
    visit_id = data.get("visit_id")

    if not patient_id or not visit_id:
        return jsonify({
            "error": "Patient ID and visit ID are required"
        }), 400

    if not valid_uuid(patient_id) or not valid_uuid(visit_id):
        return jsonify({"error": "Invalid patient ID or visit ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        result = evaluate_saved_visit(client, patient_id, visit_id)

        return jsonify({
            "message": "Patient assessment records processed successfully",
            "patient_id": patient_id,
            "visit_id": visit_id,
            "triage_result": result
        }), 200

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception as error:
        print("DATABASE TRIAGE EVALUATION ERROR:", repr(error))
        return jsonify({"error": "Unable to evaluate patient records"}), 500


# 3. Save only a completed, validated engine assessment
@triage_bp.route("/api/triage/assessments", methods=["POST"])
def save_triage_assessment():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    patient_id = data.get("patient_id")
    visit_id = data.get("visit_id")

    if not patient_id or not visit_id:
        return jsonify({
            "error": "Patient ID and visit ID are required"
        }), 400

    if not valid_uuid(patient_id) or not valid_uuid(visit_id):
        return jsonify({"error": "Invalid patient or visit ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        engine_result = evaluate_saved_visit(
            client,
            patient_id,
            visit_id
        )

        if engine_result.get("evaluation_status") != "completed":
            return jsonify({
                "error": "Clinical evaluation is not completed. Assessment was not saved.",
                "evaluation_status": engine_result.get("evaluation_status"),
                "urgency_level": None,
                "triage_result": engine_result
            }), 409

        validation = validate_engine_output(engine_result)

        if not validation["is_valid"]:
            return jsonify({
                "error": "Engine output failed validation.",
                "validation_error": validation["error"]
            }), 422

        assessment_data = {
            "patient_id": patient_id,
            "visit_id": visit_id,
            "urgency_level": engine_result["urgency_level"],
            "possible_conditions": engine_result["possible_conditions"],
            "red_flags": engine_result["red_flags"],
            "explanation": engine_result["explanation"],
            "missing_information": engine_result["missing_information"],
            "created_by": user.id
        }

        result = (
            client.table("triage_assessments")
            .insert(assessment_data)
            .execute()
        )

        return jsonify({
            "message": "Validated triage assessment saved successfully",
            "assessment": result.data
        }), 201

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception as error:
        print("TRIAGE SAVE ERROR:", repr(error))
        return jsonify({"error": "Unable to save triage assessment"}), 500


# 4. Retrieve one assessment
@triage_bp.route("/api/triage/assessments/<assessment_id>", methods=["GET"])
def get_triage_assessment(assessment_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(assessment_id):
        return jsonify({"error": "Invalid assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        result = (
            client.table("triage_assessments")
            .select("*")
            .eq("id", assessment_id)
            .single()
            .execute()
        )

        return jsonify({"assessment": result.data}), 200

    except Exception as error:
        print("TRIAGE RETRIEVAL ERROR:", repr(error))
        return jsonify({"error": "Unable to retrieve assessment"}), 500


# 5. Submit or revise doctor feedback through the atomic database function
@triage_bp.route(
    "/api/triage/assessments/<assessment_id>/feedback",
    methods=["POST"]
)
def submit_doctor_feedback(assessment_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(assessment_id):
        return jsonify({"error": "Invalid assessment ID"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    feedback = data.get("doctor_feedback")
    corrected_urgency = data.get("corrected_urgency")
    correction_reason = data.get("correction_reason")

    if feedback not in ["agree", "disagree"]:
        return jsonify({
            "error": "Feedback must be agree or disagree"
        }), 400

    if feedback == "disagree":
        if corrected_urgency not in ["Emergency", "Urgent", "Routine"]:
            return jsonify({
                "error": "Valid corrected urgency required"
            }), 400

        if not isinstance(correction_reason, str) or not correction_reason.strip():
            return jsonify({
                "error": "Correction reason required"
            }), 400
    else:
        corrected_urgency = None
        correction_reason = None

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role != "doctor":
            return jsonify({
                "error": "Only doctors can submit feedback"
            }), 403

        result = client.rpc(
            "submit_doctor_feedback",
            {
                "target_assessment_id": assessment_id,
                "feedback_value": feedback,
                "corrected_urgency_value": corrected_urgency,
                "correction_reason_value": correction_reason.strip()
                if isinstance(correction_reason, str)
                else None
            }
        ).execute()

        response_data = result.data

        if isinstance(response_data, str):
            import json
            response_data = json.loads(response_data)

        return jsonify(response_data), 200

    except Exception as error:
        error_message = str(error)
        print("DOCTOR FEEDBACK ERROR:", repr(error))

        if "Assessment not found" in error_message:
            return jsonify({"error": "Assessment not found"}), 404

        if "Only doctors" in error_message:
            return jsonify({"error": "Only doctors can submit feedback"}), 403

        if "Authentication required" in error_message:
            return jsonify({"error": "Authentication required"}), 401

        return jsonify({
            "error": "Unable to save doctor feedback"
        }), 500


# 6. Retrieve patient assessment history
@triage_bp.route(
    "/api/triage/patients/<patient_id>/history",
    methods=["GET"]
)
def get_patient_assessment_history(patient_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(patient_id):
        return jsonify({"error": "Invalid patient ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        result = (
            client.table("triage_assessments")
            .select(
                "id, visit_id, urgency_level, possible_conditions, "
                "red_flags, explanation, missing_information, "
                "doctor_feedback, corrected_urgency, "
                "correction_reason, reviewed_by, reviewed_at, created_at"
            )
            .eq("patient_id", patient_id)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify({
            "patient_id": patient_id,
            "assessment_history": result.data
        }), 200

    except Exception as error:
        print("ASSESSMENT HISTORY ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve assessment history"
        }), 500


# 7. Retrieve all feedback revisions for one assessment
@triage_bp.route(
    "/api/triage/assessments/<assessment_id>/feedback-history",
    methods=["GET"]
)
def get_doctor_feedback_history(assessment_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(assessment_id):
        return jsonify({"error": "Invalid assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role != "doctor":
            return jsonify({
                "error": "Only doctors can access feedback history"
            }), 403

        result = (
            client.table("doctor_feedback_history")
            .select(
                "id, assessment_id, doctor_id, doctor_feedback, "
                "corrected_urgency, correction_reason, reviewed_at"
            )
            .eq("assessment_id", assessment_id)
            .order("reviewed_at", desc=True)
            .execute()
        )

        return jsonify({
            "assessment_id": assessment_id,
            "feedback_history": result.data or []
        }), 200

    except Exception as error:
        print("FEEDBACK HISTORY ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve feedback history"
        }), 500
