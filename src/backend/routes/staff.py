
import uuid

from flask import Blueprint, request, jsonify

from services.staff_auth_service import (
    register_staff,
    register_admin
)

from services.auth_service import verify_user

from config.supabase_client import (
    get_admin_client,
    get_authenticated_client
)


staff_bp = Blueprint("staff", __name__)


def is_valid_uuid(value):
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def verify_admin(user, admin_client):
    role_response = (
        admin_client.table("user_roles")
        .select("role")
        .eq("user_id", user.id)
        .maybe_single()
        .execute()
    )

    return (
        role_response.data is not None
        and role_response.data.get("role") == "admin"
    )


# Normal staff registration
@staff_bp.route("/api/staff/register", methods=["POST"])
def staff_registration():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "error": "Request data is required"
        }), 400

    result, error = register_staff(data)

    if error:
        return jsonify({"error": error}), 400

    return jsonify(result), 201


# One-time Admin registration
@staff_bp.route("/api/staff/register-admin", methods=["POST"])
def admin_registration():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "error": "Request data is required"
        }), 400

    result, error = register_admin(data)

    if error:
        return jsonify({"error": error}), 400

    return jsonify(result), 201


# View pending staff (Admin only)
@staff_bp.route("/api/staff/pending", methods=["GET"])
def get_pending_staff():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    try:
        admin_client = get_admin_client()

        if not verify_admin(user, admin_client):
            return jsonify({
                "error": "Administrator access required"
            }), 403

        response = (
            admin_client.table("staff_profiles")
            .select(
                "user_id, full_name, email, phone, role, "
                "qualification, professional_registration_number, "
                "approval_status, created_at"
            )
            .eq("approval_status", "pending")
            .order("created_at", desc=False)
            .execute()
        )

        return jsonify({
            "pending_staff": response.data
        }), 200

    except Exception as error:
        print("PENDING STAFF DEBUG:", repr(error))

        return jsonify({
            "error": "Unable to retrieve pending staff"
        }), 500


# Approve staff (Admin only)
@staff_bp.route("/api/staff/<user_id>/approve", methods=["POST"])
def approve_staff(user_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not is_valid_uuid(user_id):
        return jsonify({
            "error": "Invalid staff user ID"
        }), 400

    try:
        admin_client = get_admin_client()

        if not verify_admin(user, admin_client):
            return jsonify({
                "error": "Administrator access required"
            }), 403

        auth_header = request.headers.get("Authorization", "")
        access_token = auth_header.split(" ", 1)[1]

        authenticated_client = get_authenticated_client(
            access_token
        )

        response = authenticated_client.rpc(
            "approve_staff_profile",
            {
                "target_user_id": user_id,
                "approving_admin_id": user.id
            }
        ).execute()

        return jsonify({
            "message": "Staff approved successfully",
            "staff_code": response.data
        }), 200

    except Exception as error:
        print("STAFF APPROVAL DEBUG:", repr(error))

        return jsonify({
            "error": "Staff approval failed"
        }), 400


# View all staff (Admin only)
@staff_bp.route("/api/staff/all", methods=["GET"])
def get_all_staff():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    try:
        admin_client = get_admin_client()

        if not verify_admin(user, admin_client):
            return jsonify({
                "error": "Administrator access required"
            }), 403

        response = (
            admin_client.table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, email, phone, "
                "role, qualification, professional_registration_number, "
                "approval_status, created_at, approved_at"
            )
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify({
            "message": "Staff records retrieved successfully",
            "total_staff": len(response.data),
            "staff": response.data
        }), 200

    except Exception as error:
        print("ALL STAFF DEBUG:", repr(error))

        return jsonify({
            "error": "Unable to retrieve staff records"
        }), 500
