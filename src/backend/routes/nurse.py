
import math
import uuid
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client
from services.database_error_service import describe_database_error
from services.assessment_session_context_service import find_assessment_session


nurse_bp = Blueprint("nurse", __name__)


# ==================================================
# COMMON HELPERS
# ==================================================

def validate_uuid(value):
    """Validate and normalize a UUID."""
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def get_user_client(allowed_roles):
    """
    Verify the logged-in user and their role.
    Return the user and Supabase client when authorized.
    """

    user, error = verify_user()

    if error:
        return None, None, (
            jsonify({"error": error}),
            401
        )

    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, None, (
            jsonify({"error": "Authentication token is required"}),
            401
        )

    token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return None, None, (
            jsonify({"error": "Authentication token is required"}),
            401
        )

    try:
        client = get_authenticated_client(token)

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", user.id)
            .limit(1)
            .execute()
        )

        if not role_result.data:
            return None, None, (
                jsonify({"error": "User role not found"}),
                403
            )

        role = role_result.data[0]["role"]

        if role not in allowed_roles:
            return None, None, (
                jsonify({
                    "error": "You are not authorized to perform this action"
                }),
                403
            )

    except Exception as error:
        print("USER ROLE VERIFICATION ERROR:", repr(error))

        return None, None, (
            jsonify({"error": "Unable to verify user role"}),
            403
        )

    return user, client, None


def get_visit(client, visit_id):
    """Retrieve a visit using its UUID."""

    result = (
        client.table("visits")
        .select("id, patient_id")
        .eq("id", visit_id)
        .limit(1)
        .execute()
    )

    return result.data[0] if result.data else None


def get_existing_patient(client, patient_id):
    """Check whether a patient exists."""

    result = (
        client.table("patients")
        .select("id")
        .eq("id", patient_id)
        .limit(1)
        .execute()
    )

    return result.data[0] if result.data else None


def normalize_recorded_at(value):
    """Validate an ISO timestamp and ensure it contains a timezone."""

    if value is None or value == "":
        return datetime.now(timezone.utc).isoformat()

    if not isinstance(value, str):
        raise ValueError(
            "recorded_at must be an ISO 8601 date-time string"
        )

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
    except (ValueError, OverflowError):
        raise ValueError("Invalid recorded_at date-time")

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(
            "recorded_at must include a timezone"
        )

    return parsed.isoformat()


# ==================================================
# GET: RETRIEVE PATIENTS
# ==================================================

@nurse_bp.route("/api/nurse/patients", methods=["GET"])
def get_patients():

    user, client, error_response = get_user_client(
        ["nurse", "doctor", "receptionist"]
    )

    if error_response:
        return error_response

    try:
        result = (
            client.table("patients")
            .select(
                "id, patient_code, first_name, last_name, "
                "date_of_birth, gender, phone, email, address, created_at"
            )
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify({
            "message": "Patients retrieved successfully",
            "patients": result.data or []
        }), 200

    except Exception as error:
        print("GET PATIENTS ERROR:", repr(error))

        return jsonify({
            "error": "Unable to retrieve patients"
        }), 500


# ==================================================
# POST: CREATE A PATIENT VISIT
# ==================================================

@nurse_bp.route("/api/nurse/visits", methods=["POST"])
def create_visit():

    # Receptionists can create visits as well.
    user, client, error_response = get_user_client(
        ["nurse", "doctor", "receptionist"]
    )

    if error_response:
        return error_response

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON visit details are required"
        }), 400

    patient_id = validate_uuid(data.get("patient_id"))

    if not patient_id:
        return jsonify({
            "error": "A valid patient ID is required"
        }), 400

    chief_complaint = data.get("chief_complaint")

    if (
        not isinstance(chief_complaint, str)
        or not chief_complaint.strip()
    ):
        return jsonify({
            "error": "Chief complaint is required"
        }), 400

    chief_complaint = chief_complaint.strip()

    if len(chief_complaint) > 1000:
        return jsonify({
            "error": "Chief complaint must not exceed 1000 characters"
        }), 400

    visit_type = data.get("visit_type")

    if visit_type is not None:
        if not isinstance(visit_type, str):
            return jsonify({
                "error": "Invalid visit type"
            }), 400

        visit_type = visit_type.strip() or None

    # Optional visit date.
    visit_date = data.get("visit_date")

    if visit_date is not None:
        if not isinstance(visit_date, str):
            return jsonify({
                "error": "visit_date must be an ISO date-time string"
            }), 400

        try:
            parsed_date = datetime.fromisoformat(
                visit_date.strip().replace("Z", "+00:00")
            )

            if parsed_date.tzinfo is None:
                parsed_date = parsed_date.replace(
                    tzinfo=timezone.utc
                )

            if parsed_date > datetime.now(timezone.utc):
                return jsonify({
                    "error": "Visit date cannot be in the future"
                }), 400

            visit_date = parsed_date.isoformat()

        except (ValueError, OverflowError):
            return jsonify({
                "error": "Invalid visit date format"
            }), 400

    try:
        patient = get_existing_patient(client, patient_id)

        if not patient:
            return jsonify({
                "error": "Patient not found"
            }), 404

        visit_data = {
            "patient_id": patient_id,
            "chief_complaint": chief_complaint,
            "visit_type": visit_type,
            "recorded_by": user.id
        }

        # The database supplies its default visit_date and created_at
        # when the frontend does not provide visit_date.
        if visit_date is not None:
            visit_data["visit_date"] = visit_date

        # Temporary debugging: never print access tokens.
        print("AUTH USER ID:", user.id)
        print("RECORDED BY:", visit_data["recorded_by"])
        print("VISIT INSERT DATA:", visit_data)

        result = (
            client.table("visits")
            .insert(visit_data)
            .execute()
        )

        if not result.data:
            return jsonify({
                "error": "Visit was not saved"
            }), 500

        saved_visit = result.data[0]

        return jsonify({
            "message": "Visit created successfully",
            "visit_id": saved_visit["id"],
            "visit": saved_visit
        }), 201

    except Exception as error:
        print("CREATE VISIT DATABASE ERROR:", repr(error))

        return jsonify({
            "error": "Unable to create patient visit"
        }), 500


# ==================================================
# GET: RETRIEVE VISITS
# ==================================================

@nurse_bp.route("/api/nurse/visits", methods=["GET"])
def get_visits():

    user, client, error_response = get_user_client(
        ["nurse", "doctor", "receptionist"]
    )

    if error_response:
        return error_response

    patient_id = request.args.get("patient_id")

    if patient_id:
        patient_id = validate_uuid(patient_id)

        if not patient_id:
            return jsonify({
                "error": "Invalid patient ID"
            }), 400

    try:
        query = (
            client.table("visits")
            .select("*")
            .order("created_at", desc=True)
        )

        if patient_id:
            query = query.eq("patient_id", patient_id)

        result = query.execute()

        return jsonify({
            "message": "Visits retrieved successfully",
            "visits": result.data or []
        }), 200

    except Exception as error:
        print("GET VISITS ERROR:", repr(error))

        return jsonify({
            "error": "Unable to retrieve visits"
        }), 500


# ==================================================
# POST: VERIFY AND CONTINUE A LEGACY PATIENT VISIT
# ==================================================

@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/claim",
    methods=["POST"]
)
def claim_legacy_visit(visit_id):
    """
    Verify that the selected patient owns this existing visit and permit
    the nurse/doctor to continue recording clinical information.

    Legacy visit records predate workflow tracking. This endpoint does not
    alter the visits row or invent workflow columns; symptoms, vitals and
    clinical observations continue to be saved through their existing APIs.
    The operation is safe to repeat.
    """

    user, client, error_response = get_user_client(
        ["nurse", "doctor"]
    )

    if error_response:
        return error_response

    normalized_visit_id = validate_uuid(visit_id)

    if not normalized_visit_id:
        return jsonify({
            "error": "Invalid visit ID"
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Patient ID is required to continue this visit"
        }), 400

    requested_patient_id = validate_uuid(data.get("patient_id"))

    if not requested_patient_id:
        return jsonify({
            "error": "A valid patient ID is required to continue this visit"
        }), 400

    try:
        visit = get_visit(client, normalized_visit_id)

        if not visit:
            return jsonify({
                "error": "Visit not found"
            }), 404

        if str(visit.get("patient_id")) != requested_patient_id:
            return jsonify({
                "error": "This visit does not belong to the selected patient"
            }), 409

        return jsonify({
            "message": "Existing visit verified. You can continue the clinical assessment.",
            "visit_id": normalized_visit_id,
            "patient_id": requested_patient_id,
            "workflow_status": "LEGACY",
            "continuation_allowed": True
        }), 200

    except Exception as error:
        print("LEGACY VISIT CLAIM ERROR:", repr(error))

        return jsonify({
            "error": "Unable to verify the existing patient visit"
        }), 500



# ==================================================
# POST: RECORD VITAL SIGNS
# ==================================================

@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/vitals",
    methods=["POST"]
)
def record_vital_signs(visit_id):

    user, client, error_response = get_user_client(
        ["nurse", "doctor"]
    )

    if error_response:
        return error_response

    visit_id = validate_uuid(visit_id)

    if not visit_id:
        return jsonify({
            "error": "Invalid visit ID"
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON data is required"
        }), 400

    assessment_session_id = data.get("assessment_session_id")
    if assessment_session_id and not validate_uuid(assessment_session_id):
        return jsonify({"error": "Invalid assessment session ID"}), 400

    fields = [
        "temperature",
        "heart_rate",
        "respiratory_rate",
        "systolic_bp",
        "diastolic_bp",
        "oxygen_saturation",
        "avpu"
    ]

    if not any(data.get(field) is not None for field in fields):
        return jsonify({
            "error": "At least one vital sign is required"
        }), 400

    values = {}

    for field in fields:

        value = data.get(field)

        if value is None:
            continue

        if field == "avpu":

            if (
                not isinstance(value, str)
                or value.strip().upper() not in ["A", "V", "P", "U"]
            ):
                return jsonify({
                    "error": "AVPU must be A, V, P, or U"
                }), 400

            values[field] = value.strip().upper()
            continue

        if isinstance(value, bool) or not isinstance(
            value, (int, float)
        ):
            return jsonify({
                "error": f"{field} must be numeric"
            }), 400

        if not math.isfinite(value):
            return jsonify({
                "error": f"{field} must be a finite number"
            }), 400

        if field in [
            "heart_rate",
            "respiratory_rate",
            "systolic_bp",
            "diastolic_bp"
        ]:
            if not isinstance(value, int) or value <= 0:
                return jsonify({
                    "error": f"{field} must be a positive integer"
                }), 400

        if field == "temperature" and not -50 <= value <= 100:
            return jsonify({
                "error": "Invalid temperature value"
            }), 400

        if field == "oxygen_saturation" and not 0 <= value <= 100:
            return jsonify({
                "error": "Oxygen saturation must be between 0 and 100"
            }), 400

        values[field] = value

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({
                "error": "Visit not found"
            }), 404

        if assessment_session_id and not find_assessment_session(
            client, assessment_session_id, visit_id, visit.get("patient_id")
        ):
            return jsonify({
                "error": "Assessment session does not belong to this patient and visit"
            }), 400

        # Important: insert into vital_signs, not visits.
        vital_record = {
            "visit_id": visit_id,
            "recorded_by": user.id,
            **values
        }
        if assessment_session_id:
            vital_record["assessment_session_id"] = assessment_session_id

        result = (
            client.table("vital_signs")
            .insert(vital_record)
            .execute()
        )

        return jsonify({
            "message": "Vital signs recorded successfully",
            "vital_signs": result.data or []
        }), 201

    except Exception as error:
        print("RECORD VITAL SIGNS ERROR:", repr(error))

        return jsonify({
            "error": "Failed to record vital signs"
        }), 500


# ==================================================
# GET: RETRIEVE VITAL SIGNS
# ==================================================

@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/vitals",
    methods=["GET"]
)
def get_vital_signs(visit_id):

    user, client, error_response = get_user_client(
        ["nurse", "doctor"]
    )

    if error_response:
        return error_response

    visit_id = validate_uuid(visit_id)

    if not visit_id:
        return jsonify({
            "error": "Invalid visit ID"
        }), 400

    assessment_session_id = request.args.get("assessment_session_id")
    if assessment_session_id and not validate_uuid(assessment_session_id):
        return jsonify({"error": "Invalid assessment session ID"}), 400

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({
                "error": "Visit not found"
            }), 404

        if assessment_session_id and not find_assessment_session(
            client, assessment_session_id, visit_id, visit.get("patient_id")
        ):
            return jsonify({"error": "Assessment session does not belong to this patient and visit"}), 400

        query = (
            client.table("vital_signs")
            .select("*")
            .eq("visit_id", visit_id)
        )
        if assessment_session_id:
            query = query.eq("assessment_session_id", assessment_session_id)
        result = query.execute()

        return jsonify({
            "message": "Vital signs retrieved successfully",
            "vital_signs": result.data or []
        }), 200

    except Exception as error:
        print("GET VITAL SIGNS ERROR:", repr(error))

        return jsonify({
            "error": "Failed to retrieve vital signs"
        }), 500


# ==================================================
# POST: SAVE CLINICAL OBSERVATIONS
# ==================================================

@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/observations",
    methods=["POST"]
)
def save_clinical_observations(visit_id):

    user, client, error_response = get_user_client(
        ["nurse", "doctor"]
    )

    if error_response:
        return error_response

    visit_id = validate_uuid(visit_id)

    if not visit_id:
        return jsonify({
            "error": "Invalid visit ID"
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON data is required"
        }), 400

    assessment_id = validate_uuid(
        data.get("assessment_id")
    )

    if not assessment_id:
        return jsonify({
            "error": "A valid assessment_id is required"
        }), 400

    observations = data.get("observations")

    if not isinstance(observations, list) or not observations:
        return jsonify({
            "error": "A non-empty observations list is required"
        }), 400

    if len(observations) > 200:
        return jsonify({
            "error": "Too many observations in one request"
        }), 400

    allowed_statuses = {
        "YES",
        "NO",
        "NOT_ASSESSED",
        "UNKNOWN"
    }

    allowed_value_types = {
        "BOOLEAN",
        "NUMERIC",
        "TEXT"
    }

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({
                "error": "Visit not found"
            }), 404

        if not find_assessment_session(
            client, assessment_id, visit_id, visit.get("patient_id")
        ):
            return jsonify({
                "error": "Assessment session does not belong to this patient and visit"
            }), 400

        rows = []

        for index, item in enumerate(observations):

            if not isinstance(item, dict):
                return jsonify({
                    "error": f"Observation at position {index} must be an object"
                }), 400

            code = item.get("observation_code")
            value_type = item.get("value_type")
            status = item.get("status")

            if not isinstance(code, str) or not code.strip():
                return jsonify({
                    "error": "Every observation requires observation_code"
                }), 400

            value_type = (
                value_type.upper()
                if isinstance(value_type, str)
                else value_type
            )

            status = (
                status.upper()
                if isinstance(status, str)
                else status
            )

            if value_type not in allowed_value_types:
                return jsonify({
                    "error": "value_type must be BOOLEAN, NUMERIC, or TEXT"
                }), 400

            if status not in allowed_statuses:
                return jsonify({
                    "error": "Invalid observation status"
                }), 400

            boolean_value = None
            numeric_value = None
            text_value = None

            unit = item.get("unit")

            if unit is not None and not isinstance(unit, str):
                return jsonify({
                    "error": "unit must be text"
                }), 400

            if isinstance(unit, str):
                unit = unit.strip() or None

            supplied_values = [
                item.get("boolean_value"),
                item.get("numeric_value"),
                item.get("text_value"),
                item.get("value")
            ]

            if status in {"NOT_ASSESSED", "UNKNOWN"}:

                if any(value is not None for value in supplied_values):
                    return jsonify({
                        "error": "UNKNOWN and NOT_ASSESSED observations must not contain values"
                    }), 400

                unit = None

            elif value_type == "BOOLEAN":

                supplied = item.get(
                    "boolean_value",
                    item.get("value")
                )

                if not isinstance(supplied, bool):
                    return jsonify({
                        "error": "BOOLEAN observations require a boolean value"
                    }), 400

                if status == "YES" and supplied is not True:
                    return jsonify({
                        "error": "BOOLEAN YES requires true"
                    }), 400

                if status == "NO" and supplied is not False:
                    return jsonify({
                        "error": "BOOLEAN NO requires false"
                    }), 400

                boolean_value = supplied

            elif value_type == "NUMERIC":

                supplied = item.get(
                    "numeric_value",
                    item.get("value")
                )

                if status == "YES":

                    if (
                        isinstance(supplied, bool)
                        or not isinstance(supplied, (int, float))
                        or not math.isfinite(supplied)
                    ):
                        return jsonify({
                            "error": "NUMERIC YES requires a finite numeric value"
                        }), 400

                    numeric_value = supplied

                elif supplied is not None:
                    return jsonify({
                        "error": "NUMERIC NO must not contain a numeric value"
                    }), 400

            elif value_type == "TEXT":

                supplied = item.get(
                    "text_value",
                    item.get("value")
                )

                if status == "YES":

                    if (
                        not isinstance(supplied, str)
                        or not supplied.strip()
                    ):
                        return jsonify({
                            "error": "TEXT YES requires a non-empty text value"
                        }), 400

                    text_value = supplied.strip()

                elif supplied is not None:
                    return jsonify({
                        "error": "TEXT NO must not contain a text value"
                    }), 400

            name = item.get("observation_name")

            if name is not None and not isinstance(name, str):
                return jsonify({
                    "error": "observation_name must be text"
                }), 400

            name = (
                name.strip()
                if isinstance(name, str) and name.strip()
                else code.strip()
            )

            notes = item.get("notes")

            if notes is not None and not isinstance(notes, str):
                return jsonify({
                    "error": "notes must be text"
                }), 400

            try:
                recorded_at = normalize_recorded_at(
                    item.get("recorded_at")
                )
            except ValueError as error:
                return jsonify({
                    "error": str(error)
                }), 400

            rows.append({
                "patient_id": visit["patient_id"],
                "visit_id": visit_id,
                "assessment_id": assessment_id,
                "observation_code": code.strip().lower(),
                "observation_name": name,
                "value_type": value_type,
                "status": status,
                "boolean_value": boolean_value,
                "numeric_value": numeric_value,
                "text_value": text_value,
                "unit": unit,
                "notes": (
                    notes.strip()
                    if isinstance(notes, str) and notes.strip()
                    else None
                ),
                "recorded_at": recorded_at,
                "recorded_by": user.id
            })

        result = (
            client.table("clinical_observations")
            .insert(rows)
            .execute()
        )

        return jsonify({
            "message": "Clinical observations saved successfully",
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "observations": result.data or rows
        }), 201

    except Exception as error:
        print(
            "SAVE CLINICAL OBSERVATIONS ERROR:",
            type(error).__name__,
            getattr(error, "code", ""),
        )
        message, status, code = describe_database_error(
            error,
            resource="clinical observations",
            operation="save",
            migration="20261209_add_assessment_scoped_observations.sql",
            schema_prerequisite=(
                "Confirm public.clinical_observations exists before applying that migration."
            ),
        )
        return jsonify({"error": message, "code": code}), status


# ==================================================
# GET: RETRIEVE CLINICAL OBSERVATIONS
# ==================================================

@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/observations",
    methods=["GET"]
)
def get_clinical_observations(visit_id):

    user, client, error_response = get_user_client(
        ["nurse", "doctor"]
    )

    if error_response:
        return error_response

    visit_id = validate_uuid(visit_id)

    if not visit_id:
        return jsonify({
            "error": "Invalid visit ID"
        }), 400

    assessment_id = request.args.get("assessment_id")

    if assessment_id:
        assessment_id = validate_uuid(assessment_id)

        if not assessment_id:
            return jsonify({
                "error": "Invalid assessment_id"
            }), 400

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({
                "error": "Visit not found"
            }), 404

        if assessment_id and not find_assessment_session(
            client, assessment_id, visit_id, visit.get("patient_id")
        ):
            return jsonify({
                "error": "Assessment session does not belong to this patient and visit"
            }), 400

        query = (
            client.table("clinical_observations")
            .select("*")
            .eq("visit_id", visit_id)
            .order("recorded_at", desc=True)
        )

        if assessment_id:
            query = query.eq("assessment_id", assessment_id)

        result = query.execute()

        return jsonify({
            "message": "Clinical observations retrieved successfully",
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "observations": result.data or []
        }), 200

    except Exception as error:
        print(
            "GET CLINICAL OBSERVATIONS ERROR:",
            type(error).__name__,
            getattr(error, "code", ""),
        )
        message, status, code = describe_database_error(
            error,
            resource="clinical observations",
            operation="load",
            migration="20261209_add_assessment_scoped_observations.sql",
            schema_prerequisite=(
                "Confirm public.clinical_observations exists before applying that migration."
            ),
        )
        return jsonify({"error": message, "code": code}), status


# ==================================================
# PATCH: UPDATE PREGNANCY ASSESSMENT
# ==================================================

@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/pregnancy",
    methods=["PATCH"]
)
def update_pregnancy_assessment(visit_id):

    user, client, error_response = get_user_client(
        ["nurse", "doctor"]
    )

    if error_response:
        return error_response

    visit_id = validate_uuid(visit_id)

    if not visit_id:
        return jsonify({
            "error": "Invalid visit ID"
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON data is required"
        }), 400

    pregnancy_status = data.get("pregnancy_status")
    evidence_source = data.get("evidence_source")

    allowed_statuses = {
        "PREGNANT",
        "NOT_PREGNANT",
        "UNKNOWN",
        "NOT_ASSESSED"
    }

    allowed_sources = {
        "REPORTED",
        "TEST_CONFIRMED",
        "CLINICIAN_CONFIRMED",
        "UNKNOWN"
    }

    if pregnancy_status not in allowed_statuses:
        return jsonify({
            "error": "Invalid pregnancy_status"
        }), 400

    if evidence_source not in allowed_sources:
        return jsonify({
            "error": "Invalid evidence_source"
        }), 400

    if (
        pregnancy_status in {"UNKNOWN", "NOT_ASSESSED"}
        and evidence_source != "UNKNOWN"
    ):
        return jsonify({
            "error": "UNKNOWN or NOT_ASSESSED requires UNKNOWN evidence_source"
        }), 400

    if (
        pregnancy_status in {"PREGNANT", "NOT_PREGNANT"}
        and evidence_source == "UNKNOWN"
    ):
        return jsonify({
            "error": "A known pregnancy status requires an evidence source"
        }), 400

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({
                "error": "Visit not found"
            }), 404

        update_data = {
            "pregnancy_status": pregnancy_status,
            "pregnancy_evidence_source": evidence_source,
            "pregnancy_assessed_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "pregnancy_assessed_by": user.id
        }

        result = (
            client.table("visits")
            .update(update_data)
            .eq("id", visit_id)
            .execute()
        )

        return jsonify({
            "message": "Pregnancy assessment updated successfully",
            "visit": result.data or []
        }), 200

    except Exception as error:
        print("UPDATE PREGNANCY ASSESSMENT ERROR:", repr(error))

        return jsonify({
            "error": "Failed to update pregnancy assessment"
        }), 500
