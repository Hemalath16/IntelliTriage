
from datetime import date
import re

from flask import Blueprint, request, jsonify

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client


patients_bp = Blueprint("patients", __name__)


@patients_bp.route("/api/patients", methods=["POST"])
def register_patient():

    # 1. Authenticate the user
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    # 2. Read the bearer token
    auth_header = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        return jsonify({
            "error": "Authentication token is missing"
        }), 401

    token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return jsonify({
            "error": "Authentication token is missing"
        }), 401

    client = get_authenticated_client(token)

    # 3. Check receptionist role
    try:
        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        if not role_result.data:
            return jsonify({
                "error": "Staff role not found"
            }), 403

        if role_result.data.get("role") != "receptionist":
            return jsonify({
                "error": "Only receptionists can register patients"
            }), 403

    except Exception as error:
        print("PATIENT ROLE CHECK ERROR:", repr(error))

        return jsonify({
            "error": "Unable to verify receptionist permissions"
        }), 403

    # 4. Validate JSON request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Valid JSON patient details are required"
        }), 400

    required_fields = [
        "first_name",
        "last_name",
        "date_of_birth",
        "gender",
        "phone",
        "address"
    ]

    for field in required_fields:
        value = data.get(field)

        if not isinstance(value, str) or not value.strip():
            return jsonify({
                "error": f"{field} is required"
            }), 400

    # 5. Validate date of birth
    try:
        date_of_birth = date.fromisoformat(
            data["date_of_birth"]
        )

        if date_of_birth > date.today():
            return jsonify({
                "error": "Date of birth cannot be in the future"
            }), 400

    except ValueError:
        return jsonify({
            "error": "Invalid date of birth. Use YYYY-MM-DD"
        }), 400

    # 6. Validate phone number
    phone = data["phone"].strip()

    if not re.fullmatch(r"[0-9]{10}", phone):
        return jsonify({
            "error": "Phone number must contain exactly 10 digits"
        }), 400

    # 7. Validate gender
    gender = data["gender"].strip()

    allowed_genders = [
        "Male",
        "Female",
        "Other",
        "Prefer not to say"
    ]

    if gender not in allowed_genders:
        return jsonify({
            "error": "Invalid gender selection"
        }), 400

    # 8. Validate optional email
    email = data.get("email")

    if email is not None:
        if not isinstance(email, str):
            return jsonify({
                "error": "Invalid email address"
            }), 400

        email = email.strip().lower()

        if email and not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            email
        ):
            return jsonify({
                "error": "Invalid email address"
            }), 400

    # 9. Prepare patient record
    patient_data = {
        "first_name": data["first_name"].strip(),
        "last_name": data["last_name"].strip(),
        "date_of_birth": date_of_birth.isoformat(),
        "gender": gender,
        "phone": phone,
        "email": email or None,
        "address": data["address"].strip(),
        "created_by": str(user.id)
    }

    try:
        # 10. Generate backend patient code
        code_result = client.rpc(
            "generate_patient_code"
        ).execute()

        patient_code = code_result.data

        if not patient_code:
            raise ValueError(
                "Patient code generation failed"
            )

        patient_data["patient_code"] = patient_code

        # 11. Insert patient
        result = (
            client.table("patients")
            .insert(patient_data)
            .execute()
        )

        if not result.data:
            raise ValueError(
                "Patient record was not returned"
            )

        saved_patient = result.data[0]

        return jsonify({
            "message": "Patient registered successfully",
            "patient": saved_patient
        }), 201

    except Exception as error:
        print("PATIENT REGISTRATION ERROR:", repr(error))

        return jsonify({
            "error": "Patient registration failed. Check backend logs."
        }), 500
