
from flask import Blueprint, request, jsonify
from uuid import UUID
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client
from services.missing_info_service import check_missing_information
from services.database_error_service import describe_database_error
from services.assessment_session_context_service import find_assessment_session


clinical_records_bp = Blueprint(
    "clinical_records",
    __name__
)


# Authenticate user and verify role
def get_clinical_client():

    user, error = verify_user()

    if error:
        return None, None, (jsonify({"error": error}), 401)

    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, None, (
            jsonify({"error": "Authorization token is required"}),
            401
        )

    token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return None, None, (
            jsonify({"error": "Invalid authorization token"}),
            401
        )

    try:
        client = get_authenticated_client(token)

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", user.id)
            .single()
            .execute()
        )

        role = role_result.data["role"]

        if role not in ["nurse", "doctor"]:
            return None, None, (
                jsonify({
                    "error": "Only nurses and doctors can access clinical records"
                }),
                403
            )

    except Exception as error:
        print("ROLE VERIFICATION ERROR:", repr(error))

        return None, None, (
            jsonify({"error": "Unable to verify user role"}),
            403
        )

    return client, user, None


# Validate UUID
def valid_uuid(value):

    try:
        UUID(str(value))
        return True
    except (ValueError, TypeError):
        return False


PATIENT_BLOOD_GROUPS = {
    "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"
}
PATIENT_CLINICAL_FIELDS = ("blood_group", "height_cm", "weight_kg")
PATIENT_CLINICAL_UUID_PATTERN = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)


def safe_database_error_message(error):
    """Return a short database message without identifiers or bearer credentials."""
    message = getattr(error, "message", "")
    if not isinstance(message, str) or not message.strip():
        return "Database operation failed"
    message = re.sub(r"(?i)bearer\s+\S+", "Bearer [redacted]", message)
    message = re.sub(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        "[redacted-email]",
        message,
        flags=re.IGNORECASE,
    )
    message = PATIENT_CLINICAL_UUID_PATTERN.sub("[redacted-id]", message)
    return " ".join(message.split())[:240]


def normalize_patient_measurement(value, field_name):
    """Parse a positive patient-level measurement without accepting booleans."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a positive number")
    try:
        normalized = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field_name} must be a positive number") from None
    if not normalized.is_finite() or normalized <= 0:
        raise ValueError(f"{field_name} must be greater than zero")
    if normalized >= Decimal("1000000"):
        raise ValueError(f"{field_name} is outside the supported range")
    return float(normalized)


@clinical_records_bp.route(
    "/api/clinical/patients/<patient_id>/clinical-information",
    methods=["GET", "PATCH"],
)
def patient_clinical_information(patient_id):
    """Read or partially update patient-level clinical information using existing RLS."""
    client, _user, error_response = get_clinical_client()
    if error_response:
        return error_response
    if not valid_uuid(patient_id):
        return jsonify({"error": "Invalid patient ID"}), 400

    try:
        if request.method == "GET":
            rows = (
                client.table("patients")
                .select("id, blood_group, height_cm, weight_kg")
                .eq("id", patient_id)
                .limit(1)
                .execute()
                .data
                or []
            )
            if not rows:
                return jsonify({"error": "Patient not found"}), 404
            row = rows[0]
            return jsonify({
                "patient_clinical_information": {
                    "patient_id": row.get("id"),
                    "blood_group": row.get("blood_group"),
                    "height_cm": row.get("height_cm"),
                    "weight_kg": row.get("weight_kg"),
                }
            }), 200

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "A valid JSON object is required"}), 400

        updates = {}
        if "blood_group" in data:
            value = data.get("blood_group")
            if value is not None and str(value).strip():
                if not isinstance(value, str):
                    return jsonify({"error": "Invalid blood group"}), 400
                value = value.strip()
                if value not in PATIENT_BLOOD_GROUPS:
                    return jsonify({"error": "Invalid blood group"}), 400
                updates["blood_group"] = value

        for field_name in ("height_cm", "weight_kg"):
            if field_name not in data:
                continue
            value = data.get(field_name)
            if value is None or (isinstance(value, str) and not value.strip()):
                continue
            try:
                updates[field_name] = normalize_patient_measurement(value, field_name)
            except ValueError as error:
                return jsonify({"error": str(error)}), 400

        if set(data) - set(PATIENT_CLINICAL_FIELDS):
            return jsonify({"error": "Only blood group, height, and weight may be updated"}), 400

        query = client.table("patients")
        if updates:
            rows = (
                query.update(updates)
                .eq("id", patient_id)
                .select("id, blood_group, height_cm, weight_kg")
                .execute()
                .data
                or []
            )
        else:
            rows = (
                query.select("id, blood_group, height_cm, weight_kg")
                .eq("id", patient_id)
                .limit(1)
                .execute()
                .data
                or []
            )
        if not rows:
            return jsonify({"error": "Patient not found"}), 404
        row = rows[0]
        return jsonify({
            "message": "Patient clinical information saved",
            "patient_clinical_information": {
                "patient_id": row.get("id"),
                "blood_group": row.get("blood_group"),
                "height_cm": row.get("height_cm"),
                "weight_kg": row.get("weight_kg"),
            }
        }), 200
    except Exception as error:
        sqlstate = str(getattr(error, "code", "") or "").strip().upper()
        if not re.fullmatch(r"[0-9A-Z]{5}", sqlstate):
            sqlstate = None
        print(
            "PATIENT CLINICAL INFORMATION ERROR:",
            type(error).__name__,
            "SQLSTATE:", sqlstate or "unavailable",
            "MESSAGE:", safe_database_error_message(error),
        )
        message, status, code = describe_database_error(
            error,
            resource="patient clinical information",
            operation="save" if request.method == "PATCH" else "load",
            migration="20261223_add_patient_clinical_information.sql",
        )
        response = {"error": message, "code": code}
        if sqlstate:
            response["database_sqlstate"] = sqlstate
        return jsonify(response), status


def normalize_symptom_name(value):
    """Trim and collapse whitespace without changing display capitalization."""
    return re.sub(r"\s+", " ", value).strip()


def is_symptom_duplicate_error(error):
    """Identify only the database uniqueness rule for patient symptom/day."""
    constraint_name = "uq_patient_symptom_daily_keys"

    error_parts = [str(error)]
    for attribute in ("message", "details", "hint", "code", "constraint"):
        value = getattr(error, attribute, None)
        if value is not None:
            error_parts.append(str(value))

    error_text = " ".join(error_parts).lower()
    return (
        constraint_name in error_text
        or "intellitriage_duplicate_symptom" in error_text
    )


# 1. Record patient symptoms
@clinical_records_bp.route(
    "/api/clinical/symptoms",
    methods=["POST"]
)
def record_symptoms():

    client, user, error_response = get_clinical_client()

    if error_response:
        return error_response

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    visit_id = data.get("visit_id")
    assessment_session_id = data.get("assessment_session_id")
    raw_symptom_name = data.get("symptom_name")

    if not visit_id or not raw_symptom_name or not assessment_session_id:
        return jsonify({
            "error": "Visit ID, assessment session ID and symptom name are required"
        }), 400

    if not valid_uuid(visit_id):
        return jsonify({"error": "Invalid visit ID"}), 400
    if not valid_uuid(assessment_session_id):
        return jsonify({"error": "Invalid assessment session ID"}), 400

    if not isinstance(raw_symptom_name, str):
        return jsonify({"error": "Invalid symptom name"}), 400

    symptom_name = normalize_symptom_name(raw_symptom_name)

    if not symptom_name:
        return jsonify({"error": "Invalid symptom name"}), 400

    # The database CHECK constraint accepts only lowercase values:
    # mild, moderate, severe, or unknown. Preserve this existing fix.
    raw_severity = data.get("severity")
    severity = None

    if raw_severity is not None and str(raw_severity).strip():
        severity = str(raw_severity).strip().lower()
        allowed_severities = {"mild", "moderate", "severe", "unknown"}

        if severity not in allowed_severities:
            return jsonify({
                "error": (
                    "Invalid severity. Allowed values are: "
                    "mild, moderate, severe, unknown."
                )
            }), 400

    try:
        # Verify the existing visit before inserting. Patient identity is
        # derived again inside the database trigger, so the client cannot
        # associate a symptom with a different patient.
        visit_result = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .limit(1)
            .execute()
        )

        if not visit_result.data:
            return jsonify({"error": "Visit not found"}), 404

        visit = visit_result.data[0]
        session = find_assessment_session(
            client, assessment_session_id, visit_id, visit.get("patient_id")
        )
        if not session:
            return jsonify({"error": "Assessment session does not belong to this patient and visit"}), 400

        symptom_data = {
            "visit_id": visit_id,
            "symptom_name": symptom_name,
            "description": data.get("description"),
            "duration": data.get("duration"),
            "severity": severity,
            "onset_date": data.get("onset_date"),
            "recorded_by": user.id
        }
        symptom_data["assessment_session_id"] = assessment_session_id

        # Do not accept created_at, recorded_date or patient_id from the
        # frontend. PostgreSQL assigns the actual recording timestamp and
        # derives patient/date/normalized name through the trigger.
        result = (
            client.table("patient_symptoms")
            .insert(symptom_data)
            .execute()
        )

        return jsonify({
            "message": "Patient symptoms recorded successfully",
            "symptom": result.data
        }), 201

    except Exception as error:
        if is_symptom_duplicate_error(error):
            return jsonify({
                "error": (
                    "This symptom has already been recorded for this patient "
                    "on the same calendar date (Asia/Kolkata)."
                ),
                "code": "DUPLICATE_SYMPTOM"
            }), 409

        print("SYMPTOM INSERT ERROR:", repr(error))

        return jsonify({
            "error": "Unable to record patient symptoms"
        }), 500


# 2. View symptoms for a visit
@clinical_records_bp.route(
    "/api/clinical/visits/<visit_id>/symptoms",
    methods=["GET"]
)
def get_symptoms(visit_id):

    client, user, error_response = get_clinical_client()

    if error_response:
        return error_response

    if not valid_uuid(visit_id):
        return jsonify({"error": "Invalid visit ID"}), 400

    assessment_session_id = request.args.get("assessment_session_id")
    if assessment_session_id and not valid_uuid(assessment_session_id):
        return jsonify({"error": "Invalid assessment session ID"}), 400

    try:
        if assessment_session_id:
            visit_rows = (client.table("visits").select("id, patient_id").eq("id", visit_id).limit(1).execute().data or [])
            if not visit_rows or not find_assessment_session(client, assessment_session_id, visit_id, visit_rows[0].get("patient_id")):
                return jsonify({"error": "Assessment session does not belong to this patient and visit"}), 400

        query = (
            client.table("patient_symptoms")
            .select("*")
            .eq("visit_id", visit_id)
        )
        if assessment_session_id:
            query = query.eq("assessment_session_id", assessment_session_id)
        result = query.order("created_at", desc=True).execute()

        return jsonify({
            "symptoms": result.data
        }), 200

    except Exception as error:
        print("SYMPTOM RETRIEVAL ERROR:", repr(error))

        return jsonify({
            "error": "Unable to retrieve patient symptoms"
        }), 500


# 3. Record medical history
@clinical_records_bp.route(
    "/api/clinical/medical-history",
    methods=["POST"]
)
def record_medical_history():

    client, user, error_response = get_clinical_client()

    if error_response:
        return error_response

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    patient_id = data.get("patient_id")
    condition_name = data.get("condition_name")

    if not patient_id or not condition_name:
        return jsonify({
            "error": "Patient ID and condition name are required"
        }), 400

    if not valid_uuid(patient_id):
        return jsonify({"error": "Invalid patient ID"}), 400

    if not isinstance(condition_name, str) or not condition_name.strip():
        return jsonify({"error": "Invalid condition name"}), 400

    history_data = {
        "patient_id": patient_id,
        "condition_name": condition_name.strip(),
        "description": data.get("description"),
        "diagnosed_date": data.get("diagnosed_date"),
        "status": data.get("status"),
        "recorded_by": user.id
    }

    try:
        result = (
            client.table("medical_history")
            .insert(history_data)
            .execute()
        )

        return jsonify({
            "message": "Medical history recorded successfully",
            "medical_history": result.data
        }), 201

    except Exception as error:
        print(
            "MEDICAL HISTORY INSERT ERROR:",
            type(error).__name__,
            getattr(error, "code", ""),
        )
        message, status, code = describe_database_error(
            error,
            resource="medical history",
            operation="save",
            migration="20261212_create_medical_history.sql",
        )
        return jsonify({"error": message, "code": code}), status


# 4. View medical history for a patient
@clinical_records_bp.route(
    "/api/clinical/patients/<patient_id>/medical-history",
    methods=["GET"]
)
def get_medical_history(patient_id):

    client, user, error_response = get_clinical_client()

    if error_response:
        return error_response

    if not valid_uuid(patient_id):
        return jsonify({"error": "Invalid patient ID"}), 400

    try:
        result = (
            client.table("medical_history")
            .select("*")
            .eq("patient_id", patient_id)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify({
            "medical_history": result.data
        }), 200

    except Exception as error:
        print(
            "MEDICAL HISTORY RETRIEVAL ERROR:",
            type(error).__name__,
            getattr(error, "code", ""),
        )
        message, status, code = describe_database_error(
            error,
            resource="medical history",
            operation="load",
            migration="20261212_create_medical_history.sql",
        )
        return jsonify({"error": message, "code": code}), status


# 5. Check completeness of a patient assessment
@clinical_records_bp.route(
    "/api/clinical/assessment-completeness",
    methods=["POST"]
)
def check_assessment_completeness():

    client, user, error_response = get_clinical_client()

    if error_response:
        return error_response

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
        return jsonify({
            "error": "Invalid patient ID or visit ID"
        }), 400

    try:
        # Retrieve patient information
        patient_result = (
            client.table("patients")
            .select("id, date_of_birth, gender")
            .eq("id", patient_id)
            .single()
            .execute()
        )

        if not patient_result.data:
            return jsonify({"error": "Patient not found"}), 404

        # Retrieve visit-level pregnancy information
        visit_result = (
            client.table("visits")
            .select(
                "id, patient_id, pregnancy_status, "
                "pregnancy_evidence_source"
            )
            .eq("id", visit_id)
            .single()
            .execute()
        )

        if not visit_result.data:
            return jsonify({"error": "Visit not found"}), 404

        if visit_result.data["patient_id"] != patient_id:
            return jsonify({
                "error": "Visit does not belong to this patient"
            }), 400

        # Pregnancy belongs to the visit, not the patient profile.
        patient_data = dict(patient_result.data)

        patient_data["pregnancy_status"] = (
            visit_result.data.get("pregnancy_status")
            or "NOT_ASSESSED"
        )

        patient_data["pregnancy_evidence_source"] = (
            visit_result.data.get("pregnancy_evidence_source")
            or "UNKNOWN"
        )

        # Retrieve symptoms
        symptoms_result = (
            client.table("patient_symptoms")
            .select("symptom_name, duration")
            .eq("visit_id", visit_id)
            .execute()
        )

        # Retrieve the latest vital signs, including AVPU
        vitals_result = (
            client.table("vital_signs")
            .select(
                "temperature, heart_rate, respiratory_rate, "
                "systolic_bp, diastolic_bp, oxygen_saturation, avpu"
            )
            .eq("visit_id", visit_id)
            .order("recorded_at", desc=True)
            .limit(1)
            .execute()
        )

        symptoms = symptoms_result.data or []
        vital_records = vitals_result.data or []

        vital_signs = (
            vital_records[0] if vital_records else {}
        )

        # Check completeness using existing validation service
        result = check_missing_information(
            patient_data,
            symptoms,
            vital_signs
        )

        return jsonify({
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_completeness": result
        }), 200

    except Exception as error:
        print("ASSESSMENT COMPLETENESS ERROR:", repr(error))

        return jsonify({
            "error": "Unable to check assessment completeness"
        }), 500
