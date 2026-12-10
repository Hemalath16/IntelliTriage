
import uuid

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
            jsonify({"error": "Authentication token is missing"}),
            401
        )

    token = auth_header.split(" ", 1)[1]

    try:
        client = get_authenticated_client(token)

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


# --------------------------------------------------
# GET: View patient records
# Allowed: Receptionist, nurse, doctor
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
# POST: Create a new patient visit
# Allowed: Receptionist, nurse, doctor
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

    patient_id = data.get("patient_id")
    chief_complaint = data.get("chief_complaint")
    visit_type = data.get("visit_type")

    # Validate patient ID.
    if not patient_id:
        return jsonify({
            "error": "Patient ID is required"
        }), 400

    try:
        patient_id = str(uuid.UUID(str(patient_id)))
    except (ValueError, TypeError, AttributeError):
        return jsonify({
            "error": "Invalid patient ID"
        }), 400

    # Validate chief complaint.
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
            return jsonify({
                "error": "Patient not found"
            }), 404

    except Exception as error:
        print("PATIENT VALIDATION ERROR:", repr(error))

        return jsonify({
            "error": "Unable to verify patient record"
        }), 500

    # Prepare visit using the actual public.visits columns.
    new_visit = {
        "patient_id": patient_id,
        "chief_complaint": chief_complaint,
        "visit_type": visit_type,
        "recorded_by": user.id
    }

    # --------------------------------------------------
    # TEMPORARY DEBUGGING
    # Remove these statements after resolving the RLS issue.
    # Do not print access tokens or passwords.
    # --------------------------------------------------

    print("AUTH USER ID:", user.id)
    print("RECORDED BY:", new_visit["recorded_by"])
    print("VISIT INSERT DATA:", new_visit)

    # --------------------------------------------------
    # Insert visit into Supabase
    # --------------------------------------------------

    try:
        result = (
            client.table("visits")
            .insert(new_visit)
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
