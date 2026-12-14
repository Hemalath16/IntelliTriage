
from flask import Blueprint, request, jsonify

from services.staff_login_service import login_staff
from services.auth_service import verify_user, logout_user
from config.supabase_client import get_admin_client

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/api/auth/login", methods=["POST"])
def staff_login():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Login details are required"}), 400

    result, error = login_staff(data)

    if error:
        return jsonify({"error": error}), 401

    return jsonify(result), 200


@auth_bp.route("/api/auth/me", methods=["GET"])
def get_current_user():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    try:
        admin_client = get_admin_client()

        response = (
            admin_client.table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, email, role, "
                "approval_status, specialization"
            )
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        profile = response.data

        if not profile or profile.get("approval_status") != "approved":
            return jsonify({
                "error": "Approved staff profile not found"
            }), 403

        return jsonify({
            "message": "Authenticated user retrieved successfully",
            "staff": profile
        }), 200

    except Exception as error:
        print("AUTH USER DEBUG:", repr(error))
        return jsonify({
            "error": "Unable to retrieve user details"
        }), 500


@auth_bp.route("/api/auth/logout", methods=["POST"])
def staff_logout():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    result, error = logout_user()

    if error:
        return jsonify({"error": error}), 401

    return jsonify(result), 200
