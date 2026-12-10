
import math
import uuid
from datetime import datetime, timezone

from datetime import datetime, timezone

from flask import Blueprint, request, jsonify

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client


nurse_bp = Blueprint("nurse", __name__)


# --------------------------------------------------
# HELPER: Verify user role and create authenticated client
# --------------------------------------------------

def get_user_client(allowed_roles):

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

    token = auth_header.split(" ", 1)[1]

    if not token:
        return None, None, (
            jsonify({"error": "Authentication token is required"}),
            401
        )

    try:
        client = get_authenticated_client(token)

    try:
        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", user.id)
            .single()
            .execute()
        )

        if not role_result.data:
            return None, None, (
                jsonify({"error": "User role not found"}),
                403
            )

        role = role_result.data["role"]

        if role not in allowed_roles:
            return None, None, (
                jsonify({"error": "You are not authorized to perform this action"}),
                403
            )

    except Exception as error:
        print("USER ROLE VERIFICATION ERROR:", repr(error))

        return None, None, (
            jsonify({"error": "Unable to verify user role"}),
            403
        )

    return user, client, None


# --------------------------------------------------
# HELPER: Validate UUID
# --------------------------------------------------

def validate_uuid(value):

    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


# --------------------------------------------------
# HELPER: Check whether visit exists
# --------------------------------------------------

def get_visit(client, visit_id):

    result = (
        client.table("visits")
        .select("id, patient_id")
        .eq("id", visit_id)
        .limit(1)
        .execute()
    )

    if not result.data:
        return None

    return result.data[0]


# --------------------------------------------------
# GET: Retrieve patients
# --------------------------------------------------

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
            "patients": result.data
        }), 200

    except Exception as error:
        print("GET PATIENTS ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve patients"
        }), 500


# --------------------------------------------------
# POST: Create a patient visit
# --------------------------------------------------

@nurse_bp.route("/api/nurse/visits", methods=["POST"])
def create_visit():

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
        return jsonify({"error": "Valid patient ID is required"}), 400

    chief_complaint = data.get("chief_complaint")

    if not isinstance(chief_complaint, str) or not chief_complaint.strip():
        return jsonify({
            "error": "Chief complaint is required"
        }), 400

    chief_complaint = chief_complaint.strip()

    if len(chief_complaint) > 1000:
        return jsonify({
            "error": "Chief complaint must not exceed 1000 characters"
        }), 400

    # Validate optional visit type.
    if visit_type is not None:
        if not isinstance(visit_type, str):
            return jsonify({
                "error": "Invalid visit type"
            }), 400

        visit_type = visit_type.strip() or None

    # Verify that the patient exists.
    try:
        patient_result = (
            client.table("patients")
            .select("id")
            .eq("id", patient_id)
            .limit(1)
            .execute()
        )

        if not patient_result.data:
            return jsonify({"error": "Patient not found"}), 404

        visit_data = {
            "patient_id": patient_id,
            "chief_complaint": chief_complaint,
            "visit_type": visit_type,
            "recorded_by": user.id
        }

        result = (
            client.table("visits")
            .insert(visit_data)
            .execute()
        )

        return jsonify({
            "message": "Visit created successfully",
            "visit": result.data
        }), 201

    except Exception as error:
        print("VISIT CREATION ERROR:", repr(error))
        return jsonify({
            "error": "Visit creation failed"
        }), 500


    # --------------------------------------------------
    # TEMPORARY DEBUGGING
    # Remove these statements after resolving the RLS issue.
    # Do not print access tokens or passwords.
    # --------------------------------------------------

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
            return jsonify({"error": "Invalid patient ID"}), 400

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
            "visits": result.data
        }), 200

    except Exception as error:
        print("GET VISITS ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve visits"
        }), 500


    # --------------------------------------------------
    # Insert visit into Supabase
    # --------------------------------------------------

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
        return jsonify({"error": "Invalid visit ID"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON data is required"}), 400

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
            values[field] = None
            continue

        if field == "avpu":

            if (
                not isinstance(value, str)
                or value.strip().upper() not in ["A", "V", "P", "U"]
            ):
                return jsonify({
                    "error": "avpu must be A, V, P, or U"
                }), 400

            values[field] = value.strip().upper()
            continue

        if isinstance(value, bool) or not isinstance(value, (int, float)):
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
                "error": "oxygen_saturation must be between 0 and 100"
            }), 400

        values[field] = value

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        values["visit_id"] = visit_id
        values["recorded_by"] = user.id

        result = (
            client.table("visits")
            .insert(new_visit)
            .execute()
        )

        return jsonify({
            "message": "Vital signs recorded successfully",
            "vital_signs": result.data
        }), 201

    except Exception as error:
        print("RECORD VITAL SIGNS ERROR:", repr(error))
        return jsonify({
            "error": "Failed to record vital signs"
        }), 500


# --------------------------------------------------
# GET: Retrieve vital signs
# --------------------------------------------------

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
        return jsonify({"error": "Invalid visit ID"}), 400

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        result = (
            client.table("vital_signs")
            .select("*")
            .eq("visit_id", visit_id)
            .order("recorded_at", desc=True)
            .execute()
        )

        return jsonify({
            "message": "Vital signs retrieved successfully",
            "vital_signs": result.data
        }), 200

    except Exception as error:
        print("GET VITAL SIGNS ERROR:", repr(error))
        return jsonify({
            "error": "Failed to retrieve vital signs"
        }), 500


<<<<<<< HEAD
# --------------------------------------------------
# POST: Save clinical observations
# --------------------------------------------------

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

=======
# INTELLITRIAGE_OBSERVATION_API_INTEGRATION
# Observation records are append-only. Repeated observation codes are allowed.
# The assessment_id identifies one assessment session within a visit.


def _integration_uuid(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _integration_recorded_at(value):
    """Return a timezone-aware ISO timestamp, defaulting to UTC now."""
    if value is None or value == "":
        return datetime.now(timezone.utc).isoformat()

    if not isinstance(value, str):
        raise ValueError("recorded_at must be an ISO 8601 date-time string")

    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        raise ValueError("recorded_at must be a valid ISO 8601 date-time")

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("recorded_at must include a timezone offset")

    return parsed.isoformat()


def _integration_visit(client, visit_id):
    result = (
        client.table("visits")
        .select("id, patient_id")
        .eq("id", visit_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/observations",
    methods=["POST"],
)
def save_clinical_observations(visit_id):
    user, client, error_response = get_user_client(["nurse", "doctor"])
    if error_response:
        return error_response

    visit_id = _integration_uuid(visit_id)
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
    if not visit_id:
        return jsonify({"error": "Invalid visit ID"}), 400

    data = request.get_json(silent=True)
<<<<<<< HEAD

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON data is required"}), 400

    observations = data.get("observations")

=======
    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON data is required"}), 400

    assessment_id = _integration_uuid(data.get("assessment_id"))
    if not assessment_id:
        return jsonify({
            "error": "A valid assessment_id is required for observation history"
        }), 400

    observations = data.get("observations")
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
    if not isinstance(observations, list) or not observations:
        return jsonify({
            "error": "A non-empty observations list is required"
        }), 400
<<<<<<< HEAD

    if len(observations) > 200:
        return jsonify({
            "error": "Too many observations in one request"
        }), 400

    allowed_statuses = [
        "YES",
        "NO",
        "NOT_ASSESSED",
        "UNKNOWN"
    ]

    allowed_value_types = [
        "BOOLEAN",
        "NUMERIC",
        "TEXT"
    ]

    try:
        visit = get_visit(client, visit_id)

=======
    if len(observations) > 200:
        return jsonify({"error": "Too many observations in one request"}), 400

    allowed_statuses = {"YES", "NO", "NOT_ASSESSED", "UNKNOWN"}
    allowed_value_types = {"BOOLEAN", "NUMERIC", "TEXT"}

    try:
        visit = _integration_visit(client, visit_id)
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        rows = []
<<<<<<< HEAD

        for item in observations:

            if not isinstance(item, dict):
                return jsonify({
                    "error": "Each observation must be an object"
                }), 400

            observation_code = item.get("observation_code")
            value_type = item.get("value_type")
            status = item.get("status")

            if (
                not isinstance(observation_code, str)
                or not observation_code.strip()
            ):
                return jsonify({
                    "error": "Every observation requires an observation_code"
                }), 400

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

            if unit is not None:
                if not isinstance(unit, str):
                    return jsonify({"error": "Unit must be text"}), 400
                unit = unit.strip() or None

            if status in ["NOT_ASSESSED", "UNKNOWN"]:
                if any(
                    item.get(field) is not None
                    for field in [
                        "boolean_value",
                        "numeric_value",
                        "text_value",
                        "value"
                    ]
                ):
                    return jsonify({
                        "error": (
                            "Values must be null for NOT_ASSESSED "
                            "or UNKNOWN observations"
                        )
                    }), 400

                unit = None

            elif value_type == "BOOLEAN":

                if status == "YES":
                    supplied = item.get("boolean_value", item.get("value"))

                    if not isinstance(supplied, bool) or supplied is not True:
                        return jsonify({
                            "error": "BOOLEAN YES requires boolean_value true"
                        }), 400

                    boolean_value = True

                else:
                    supplied = item.get("boolean_value", item.get("value"))

                    if supplied is not False:
                        return jsonify({
                            "error": "BOOLEAN NO requires boolean_value false"
                        }), 400

                    boolean_value = False

            elif value_type == "NUMERIC":

                if status == "YES":
                    supplied = item.get("numeric_value", item.get("value"))

                    if (
                        isinstance(supplied, bool)
                        or not isinstance(supplied, (int, float))
                        or not math.isfinite(supplied)
                    ):
                        return jsonify({
                            "error": "NUMERIC YES requires a finite numeric value"
                        }), 400

                    numeric_value = supplied

                elif any(
                    item.get(field) is not None
                    for field in ["numeric_value", "value"]
                ):
                    return jsonify({
                        "error": "NUMERIC NO must not contain a numeric value"
                    }), 400

            elif value_type == "TEXT":

                if status == "YES":
                    supplied = item.get("text_value", item.get("value"))

                    if not isinstance(supplied, str) or not supplied.strip():
                        return jsonify({
                            "error": "TEXT YES requires a non-empty text value"
                        }), 400

                    text_value = supplied.strip()

                elif any(
                    item.get(field) is not None
                    for field in ["text_value", "value"]
                ):
                    return jsonify({
                        "error": "TEXT NO must not contain a text value"
                    }), 400

            observation_name = item.get("observation_name")

            if observation_name is not None:
                if not isinstance(observation_name, str):
                    return jsonify({
                        "error": "observation_name must be text"
                    }), 400
                observation_name = observation_name.strip() or None

            notes = item.get("notes")

            if notes is not None and not isinstance(notes, str):
                return jsonify({"error": "notes must be text"}), 400

            recorded_at = item.get("recorded_at")

            if recorded_at is not None:
                if not isinstance(recorded_at, str):
                    return jsonify({
                        "error": "recorded_at must be an ISO date-time string"
                    }), 400

                try:
                    datetime.fromisoformat(
                        recorded_at.replace("Z", "+00:00")
                    )
                except ValueError:
                    return jsonify({
                        "error": "Invalid recorded_at date-time"
                    }), 400

            rows.append({
                "patient_id": visit["patient_id"],
                "visit_id": visit_id,
                "observation_code": observation_code.strip(),
                "observation_name": observation_name,
=======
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
                    "error": f"Observation at position {index} requires observation_code"
                }), 400

            value_type = value_type.upper() if isinstance(value_type, str) else value_type
            status = status.upper() if isinstance(status, str) else status
            if value_type not in allowed_value_types:
                return jsonify({"error": "value_type must be BOOLEAN, NUMERIC, or TEXT"}), 400
            if status not in allowed_statuses:
                return jsonify({"error": "Invalid observation status"}), 400

            supplied_values = [
                item.get("boolean_value"),
                item.get("numeric_value"),
                item.get("text_value"),
                item.get("value"),
            ]
            boolean_value = numeric_value = text_value = None
            unit = item.get("unit")
            if unit is not None and not isinstance(unit, str):
                return jsonify({"error": "unit must be text"}), 400
            if unit is not None:
                unit = unit.strip() or None

            if status in {"NOT_ASSESSED", "UNKNOWN"}:
                if any(value is not None for value in supplied_values):
                    return jsonify({
                        "error": "NOT_ASSESSED and UNKNOWN observations must not contain a value"
                    }), 400
                unit = None
            elif value_type == "BOOLEAN":
                supplied = item.get("boolean_value", item.get("value"))
                if not isinstance(supplied, bool):
                    return jsonify({"error": "BOOLEAN observations require a boolean value"}), 400
                if (status == "YES" and supplied is not True) or (status == "NO" and supplied is not False):
                    return jsonify({"error": "BOOLEAN value must agree with YES or NO status"}), 400
                boolean_value = supplied
            elif value_type == "NUMERIC":
                supplied = item.get("numeric_value", item.get("value"))
                if status == "YES":
                    if isinstance(supplied, bool) or not isinstance(supplied, (int, float)) or not math.isfinite(supplied):
                        return jsonify({"error": "NUMERIC YES requires a finite numeric value"}), 400
                    numeric_value = supplied
                elif supplied is not None:
                    return jsonify({"error": "NUMERIC NO must not contain a numeric value"}), 400
            else:  # TEXT
                supplied = item.get("text_value", item.get("value"))
                if status == "YES":
                    if not isinstance(supplied, str) or not supplied.strip():
                        return jsonify({"error": "TEXT YES requires a non-empty text value"}), 400
                    text_value = supplied.strip()
                elif supplied is not None:
                    return jsonify({"error": "TEXT NO must not contain a text value"}), 400

            name = item.get("observation_name")
            if name is not None and not isinstance(name, str):
                return jsonify({"error": "observation_name must be text"}), 400
            name = name.strip() if isinstance(name, str) and name.strip() else code.strip()

            notes = item.get("notes")
            if notes is not None and not isinstance(notes, str):
                return jsonify({"error": "notes must be text"}), 400

            try:
                recorded_at = _integration_recorded_at(item.get("recorded_at"))
            except ValueError as error:
                return jsonify({"error": str(error)}), 400

            # Deliberately no uniqueness check on (visit_id, observation_code).
            rows.append({
                "patient_id": visit["patient_id"],
                "visit_id": visit_id,
                "assessment_id": assessment_id,
                "observation_code": code.strip().lower(),
                "observation_name": name,
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
                "value_type": value_type,
                "status": status,
                "boolean_value": boolean_value,
                "numeric_value": numeric_value,
                "text_value": text_value,
                "unit": unit,
<<<<<<< HEAD
                "notes": notes.strip() if notes else None,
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
            "observations": result.data
=======
                "notes": notes.strip() if isinstance(notes, str) and notes.strip() else None,
                "recorded_at": recorded_at,
                "recorded_by": user.id,
            })

        result = client.table("clinical_observations").insert(rows).execute()
        return jsonify({
            "message": "Clinical observations saved successfully",
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "observations": result.data or rows,
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
        }), 201

    except Exception as error:
        print("SAVE CLINICAL OBSERVATIONS ERROR:", repr(error))
<<<<<<< HEAD
        return jsonify({
            "error": "Failed to save clinical observations"
        }), 500


# --------------------------------------------------
# GET: Retrieve clinical observations
# --------------------------------------------------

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
        return jsonify({"error": "Invalid visit ID"}), 400

    try:
        visit = get_visit(client, visit_id)

        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        result = (
=======
        return jsonify({"error": "Failed to save clinical observations"}), 500


@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/observations",
    methods=["GET"],
)
def get_clinical_observations(visit_id):
    user, client, error_response = get_user_client(["nurse", "doctor"])
    if error_response:
        return error_response

    visit_id = _integration_uuid(visit_id)
    if not visit_id:
        return jsonify({"error": "Invalid visit ID"}), 400

    assessment_id = request.args.get("assessment_id")
    if assessment_id:
        assessment_id = _integration_uuid(assessment_id)
        if not assessment_id:
            return jsonify({"error": "Invalid assessment_id"}), 400

    try:
        visit = _integration_visit(client, visit_id)
        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        query = (
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
            client.table("clinical_observations")
            .select("*")
            .eq("visit_id", visit_id)
            .order("recorded_at", desc=True)
<<<<<<< HEAD
            .execute()
        )
=======
        )
        if assessment_id:
            query = query.eq("assessment_id", assessment_id)
        result = query.execute()
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948

        return jsonify({
            "message": "Clinical observations retrieved successfully",
            "visit_id": visit_id,
<<<<<<< HEAD
            "observations": result.data
=======
            "assessment_id": assessment_id,
            "observations": result.data or [],
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
        }), 200

    except Exception as error:
        print("GET CLINICAL OBSERVATIONS ERROR:", repr(error))
<<<<<<< HEAD
        return jsonify({
            "error": "Failed to retrieve clinical observations"
        }), 500


# --------------------------------------------------
# PATCH: Update visit pregnancy assessment
# --------------------------------------------------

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

=======
        return jsonify({"error": "Failed to retrieve clinical observations"}), 500


@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/pregnancy",
    methods=["PATCH"],
)
def update_pregnancy_assessment(visit_id):
    user, client, error_response = get_user_client(["nurse", "doctor"])
    if error_response:
        return error_response

    visit_id = _integration_uuid(visit_id)
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
    if not visit_id:
        return jsonify({"error": "Invalid visit ID"}), 400

    data = request.get_json(silent=True)
<<<<<<< HEAD

=======
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON data is required"}), 400

    pregnancy_status = data.get("pregnancy_status")
    evidence_source = data.get("evidence_source")
<<<<<<< HEAD

    allowed_statuses = [
        "PREGNANT",
        "NOT_PREGNANT",
        "UNKNOWN",
        "NOT_ASSESSED"
    ]

    allowed_sources = [
        "REPORTED",
        "TEST_CONFIRMED",
        "CLINICIAN_CONFIRMED",
        "UNKNOWN"
    ]

    if pregnancy_status not in allowed_statuses:
        return jsonify({
            "error": "Invalid pregnancy_status"
        }), 400

    if evidence_source not in allowed_sources:
        return jsonify({
            "error": "Invalid evidence_source"
        }), 400

    if pregnancy_status in ["UNKNOWN", "NOT_ASSESSED"]:
        if evidence_source != "UNKNOWN":
            return jsonify({
                "error": (
                    "UNKNOWN or NOT_ASSESSED pregnancy status "
                    "requires UNKNOWN evidence_source"
                )
            }), 400

    elif evidence_source == "UNKNOWN":
        return jsonify({
            "error": (
                "A known pregnancy status requires an evidence source"
            )
        }), 400

    try:
        visit = get_visit(client, visit_id)

=======
    allowed_statuses = {"PREGNANT", "NOT_PREGNANT", "UNKNOWN", "NOT_ASSESSED"}
    allowed_sources = {"REPORTED", "TEST_CONFIRMED", "CLINICIAN_CONFIRMED", "UNKNOWN"}

    if pregnancy_status not in allowed_statuses:
        return jsonify({"error": "Invalid pregnancy_status"}), 400
    if evidence_source not in allowed_sources:
        return jsonify({"error": "Invalid evidence_source"}), 400
    if pregnancy_status in {"UNKNOWN", "NOT_ASSESSED"} and evidence_source != "UNKNOWN":
        return jsonify({"error": "UNKNOWN or NOT_ASSESSED requires UNKNOWN evidence_source"}), 400
    if pregnancy_status in {"PREGNANT", "NOT_PREGNANT"} and evidence_source == "UNKNOWN":
        return jsonify({"error": "A known pregnancy status requires an evidence source"}), 400

    try:
        visit = _integration_visit(client, visit_id)
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        update_data = {
            "pregnancy_status": pregnancy_status,
            "pregnancy_evidence_source": evidence_source,
<<<<<<< HEAD
            "pregnancy_assessed_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "pregnancy_assessed_by": user.id
        }

=======
            "pregnancy_assessed_at": datetime.now(timezone.utc).isoformat(),
            "pregnancy_assessed_by": user.id,
        }
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
        result = (
            client.table("visits")
            .update(update_data)
            .eq("id", visit_id)
            .execute()
        )
<<<<<<< HEAD

        return jsonify({
            "message": "Pregnancy assessment updated successfully",
            "visit": result.data
=======
        return jsonify({
            "message": "Pregnancy assessment updated successfully",
            "visit": result.data or [],
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
        }), 200

    except Exception as error:
        print("UPDATE PREGNANCY ASSESSMENT ERROR:", repr(error))
<<<<<<< HEAD
        return jsonify({
            "error": "Failed to update pregnancy assessment"
        }), 500
=======
        return jsonify({"error": "Failed to update pregnancy assessment"}), 500
>>>>>>> fa9e7cc6ee25e8613f084a70034ff3e1e9ee5948
