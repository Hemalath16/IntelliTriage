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

from services.clinical_observation_contract_service import (
    build_current_observation_snapshot_from_database_rows,
)

triage_bp = Blueprint("triage", __name__)

ALLOWED_ROLES = ["nurse", "doctor"]


<<<<<<< HEAD
# Core observations used for adult IITT high-risk vital-sign checks.
REQUIRED_VITALS = [
    "heart_rate",
    "respiratory_rate",
    "temperature",
    "oxygen_saturation",
]

# Blood pressure is additionally required when the patient
# is recorded as pregnant.
PREGNANCY_REQUIRED_VITALS = [
    "systolic_bp",
    "diastolic_bp",
]

VALID_AVPU_VALUES = [
    "A",
    "V",
    "P",
    "U",
]

VALID_OBSERVATION_STATUSES = [
    "YES",
    "NO",
    "NOT_ASSESSED",
    "UNKNOWN",
]

VALID_PREGNANCY_STATUSES = [
    "PREGNANT",
    "NOT_PREGNANT",
    "UNKNOWN",
    "NOT_ASSESSED",
    "NOT_APPLICABLE",
]


def _is_numeric(value):
    """Return True only for finite numeric values."""

    if isinstance(value, bool):
        return False

    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _is_valid_iso_datetime(value):
=======
def calculate_age(date_of_birth):
>>>>>>> backend
    """
    Calculate age accurately from a date of birth.

    Supports Python date objects, datetime objects and ISO date strings.
    Returns None if the date is missing, invalid or in the future.
    """

<<<<<<< HEAD
    if not isinstance(value, str) or not value.strip():
        return False

    timestamp = value.strip()

    # A date alone is not a date-time.
    if "T" not in timestamp.upper():
        return False

    try:
        parsed = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        # Require an explicit timezone offset.
        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )

    except (ValueError, OverflowError):
        return False


def _validate_observations(clinical_observations, errors, missing):
    """
    Validate structured clinical observations.

    Expected format:

    [
        {
            "observation_name": "respiratory_distress",
            "status": "YES",
            "value": None,
            "unit": None,
            "notes": "Accessory muscle use observed",
            "recorded_at": None
        }
    ]

    Missing observations are not interpreted as negative.
    """

    if clinical_observations is None:
        return

    if not isinstance(clinical_observations, list):
        errors.append("Clinical observations must be a list.")
        return

    seen_names = set()

    for index, observation in enumerate(clinical_observations):

        prefix = f"Clinical observation at position {index}"

        if not isinstance(observation, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        # Validate observation name.
        name = observation.get("observation_name")

        if not isinstance(name, str) or not name.strip():
            errors.append(
                f"{prefix} requires a valid observation_name."
            )
            continue

        normalized_name = name.strip().lower()

        if normalized_name in seen_names:
            errors.append(
                f"Duplicate clinical observation: {normalized_name}."
            )
        else:
            seen_names.add(normalized_name)

        # Validate observation status.
        status = observation.get("status")

        if not isinstance(status, str):
            errors.append(
                f"{prefix} requires a valid observation status."
            )
        elif status.strip().upper() not in VALID_OBSERVATION_STATUSES:
            errors.append(
                f"{prefix} status must be YES, NO, "
                "NOT_ASSESSED, or UNKNOWN."
            )

        # Validate optional value.
        value = observation.get("value")

        if value is not None and not isinstance(
            value, (str, int, float, bool)
        ):
            errors.append(
                f"{prefix} value must be a simple data value."
            )

        # Validate optional unit.
        unit = observation.get("unit")

        if unit is not None and not isinstance(unit, str):
            errors.append(
                f"{prefix} unit must be text."
            )

        # Validate optional notes.
        notes = observation.get("notes")

        if notes is not None and not isinstance(notes, str):
            errors.append(
                f"{prefix} notes must be text."
            )

        # Validate optional recording date and time.
        recorded_at = observation.get("recorded_at")

        if recorded_at is not None:
            if not _is_valid_iso_datetime(recorded_at):
                errors.append(
                    f"{prefix} recorded_at must be a valid "
                    "timezone-aware ISO 8601 date-time string."
                )
=======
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
>>>>>>> backend


def normalize_symptom(value):
    if not isinstance(value, str):
        return ""

<<<<<<< HEAD
    The fourth argument is optional to preserve compatibility
    with existing calls using three arguments.

    This function validates input only. It does not perform
    clinical urgency classification.
    """
=======
    return re.sub(r"\s+", " ", value.strip().casefold())
>>>>>>> backend


<<<<<<< HEAD
    # 1. Validate patient information.
    if not isinstance(patient, dict):
        return {
            "is_valid": False,
            "errors": [
                "Patient information must be an object."
            ],
            "missing_information": [],
        }

    # 2. Validate patient age.
    age = patient.get("age")
=======
def deduplicate_symptoms(symptoms):
    unique_symptoms = []
    symptom_indexes = {}

    for symptom in symptoms:
        if not isinstance(symptom, dict):
            continue

        name = symptom.get("symptom_name")
        normalized_name = normalize_symptom(name)
>>>>>>> backend

        if not normalized_name:
            continue

<<<<<<< HEAD
        if not numeric_age.is_integer():
            errors.append(
                "Patient age must be a whole number."
            )
        elif numeric_age < 12:
            errors.append(
                "The adult IITT assessment supports patients "
                "aged 12 years and above."
            )

    # 3. Validate pregnancy status when supplied.
    pregnancy_status = patient.get("pregnancy_status")

    normalized_pregnancy_status = None

    if pregnancy_status is not None:

        if not isinstance(pregnancy_status, str):
            errors.append(
                "Pregnancy status must be PREGNANT, NOT_PREGNANT, "
                "UNKNOWN, NOT_ASSESSED, or NOT_APPLICABLE."
            )
=======
        if normalized_name not in symptom_indexes:
            symptom_indexes[normalized_name] = len(unique_symptoms)
            unique_symptoms.append(dict(symptom))

>>>>>>> backend
        else:
            existing = unique_symptoms[symptom_indexes[normalized_name]]

            for field in ["description", "duration", "severity"]:
                if not existing.get(field) and symptom.get(field):
                    existing[field] = symptom[field]

<<<<<<< HEAD
    # 4. Validate symptoms.
    if not isinstance(symptoms, list) or not symptoms:
        missing.append("Symptoms")
=======
    return unique_symptoms
>>>>>>> backend


<<<<<<< HEAD
    # 5. Validate vital signs.
    if not isinstance(vital_signs, dict):
        errors.append(
            "Vital signs must be an object."
        )
        vital_signs = {}
=======
def get_user_client(user):
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, None
>>>>>>> backend

    token = auth_header.split(" ", 1)[1]
    client = get_authenticated_client(token)

<<<<<<< HEAD
    if normalized_pregnancy_status == "PREGNANT":
        required_vitals.extend(PREGNANCY_REQUIRED_VITALS)

    for field in required_vitals:

        value = vital_signs.get(field)

        if value is None or value == "":
            missing.append(field)

        elif not _is_numeric(value):
            errors.append(
                f"{field} must be a valid numeric value."
            )

    # 6. Validate AVPU.
    avpu = vital_signs.get("avpu")

    if avpu is None or avpu == "":
        missing.append("avpu")

    elif (
        not isinstance(avpu, str)
        or avpu.strip().upper() not in VALID_AVPU_VALUES
    ):
        errors.append(
            "avpu must be A, V, P, or U."
        )

    # 7. Validate structured clinical observations.
    _validate_observations(
        clinical_observations,
        errors,
        missing,
=======
    role_result = (
        client.table("user_roles")
        .select("role")
        .eq("user_id", user.id)
        .single()
        .execute()
>>>>>>> backend
    )

    return client, role_result.data["role"]


def load_visit_assessment_records(client, patient_id, visit_id, assessment_id):
    """Load one visit and one assessment's observations without mixing reassessments."""
    patient_result = (
        client.table("patients")
        .select("id, date_of_birth, gender")
        .eq("id", patient_id)
        .single()
        .execute()
    )
    if not patient_result.data:
        raise ValueError("Patient not found")

    patient = dict(patient_result.data)
    patient["age"] = calculate_age(patient.get("date_of_birth"))

    visit_result = (
        client.table("visits")
        .select(
            "id, patient_id, pregnancy_status, pregnancy_evidence_source, "
            "pregnancy_assessed_at, pregnancy_assessed_by"
        )
        .eq("id", visit_id)
        .single()
        .execute()
    )
    if not visit_result.data:
        raise ValueError("Visit not found")

    visit = visit_result.data
    if visit.get("patient_id") != patient_id:
        raise ValueError("Visit does not belong to this patient")

    # Member 2's visit-level context is normalized to Member 3's accepted values.
    patient["pregnancy_status"] = (
        visit.get("pregnancy_status") or "NOT_ASSESSED"
    )
    patient["pregnancy_evidence_source"] = (
        visit.get("pregnancy_evidence_source") or "UNKNOWN"
    )
    patient["pregnancy_assessed_at"] = visit.get("pregnancy_assessed_at")
    patient["pregnancy_assessed_by"] = visit.get("pregnancy_assessed_by")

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

    observations_result = (
        client.table("clinical_observations")
        .select(
            "observation_id, visit_id, assessment_id, observation_code, "
            "observation_name, value_type, status, boolean_value, "
            "numeric_value, text_value, unit, notes, recorded_at, recorded_by"
        )
        .eq("visit_id", visit_id)
        .eq("assessment_id", assessment_id)
        .order("recorded_at", desc=True)
        .execute()
    )

    snapshot = build_current_observation_snapshot_from_database_rows(
        observations_result.data or [],
        visit_id,
        assessment_id,
    )
    if not snapshot["is_valid"]:
        raise ValueError(
            "Stored clinical observation history is invalid: "
            + "; ".join(snapshot.get("errors", []))
        )

    clinical_observations = list(snapshot["current_observations"])

    # Conflicting latest findings are explicitly represented as UNKNOWN,
    # never converted into YES or NO and never silently used as a finding.
    for conflict in snapshot.get("conflicting_observations", []):
        conflict_records = conflict.get("records", [])
        latest_record = conflict_records[0] if conflict_records else {}
        code = conflict.get("observation_code")
        if not code:
            continue
        clinical_observations.append({
            "observation_code": code,
            "observation_name": code,
            "value_type": latest_record.get("value_type", "TEXT"),
            "status": "UNKNOWN",
            "value": None,
            "unit": None,
            "notes": conflict.get("reason", "Conflicting latest observations require clinician review."),
            "recorded_at": latest_record.get("recorded_at"),
        })

    return patient, symptoms, vital_signs, clinical_observations, visit, snapshot


def evaluate_saved_visit(client, patient_id, visit_id, assessment_id):
    (
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
        visit,
        snapshot,
    ) = load_visit_assessment_records(
        client,
        patient_id,
        visit_id,
        assessment_id,
    )

    # Member 3's evaluator remains in draft/shadow mode. It cannot set urgency.
    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
    )
    result["clinical_observation_history"] = {
        "visit_id": visit_id,
        "assessment_id": assessment_id,
        "history_record_count": snapshot.get("history_record_count", 0),
        "current_observation_count": snapshot.get("current_observation_count", 0),
        "conflicting_observations": snapshot.get("conflicting_observations", []),
    }
    return result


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
    assessment_id = data.get("assessment_id")

    if not patient_id or not visit_id or not assessment_id:
        return jsonify({
            "error": "Patient ID, visit ID and assessment ID are required"
        }), 400

    if (
        not valid_uuid(patient_id)
        or not valid_uuid(visit_id)
        or not valid_uuid(assessment_id)
    ):
        return jsonify({"error": "Invalid patient, visit or assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        result = evaluate_saved_visit(client, patient_id, visit_id, assessment_id)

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
    assessment_id = data.get("assessment_id")

    if not patient_id or not visit_id or not assessment_id:
        return jsonify({
            "error": "Patient ID, visit ID and assessment ID are required"
        }), 400

    if (
        not valid_uuid(patient_id)
        or not valid_uuid(visit_id)
        or not valid_uuid(assessment_id)
    ):
        return jsonify({"error": "Invalid patient, visit or assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        engine_result = evaluate_saved_visit(
            client,
            patient_id,
            visit_id,
            assessment_id,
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
            # Reuse the assessment-session UUID that scopes its observations.
            "id": assessment_id,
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