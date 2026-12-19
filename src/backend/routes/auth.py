
from flask import Blueprint, request, jsonify
from supabase import create_client

from services.staff_login_service import login_staff
from services.auth_service import verify_user, logout_user
from config.supabase_client import (
    SUPABASE_KEY,
    SUPABASE_URL,
    get_admin_client,
)
from services.supabase_api_key import client_options_for_api_key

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


@auth_bp.route("/api/auth/refresh", methods=["POST"])
def refresh_staff_session():
    """Rotate an expired staff access token using its Supabase refresh token."""
    data = request.get_json(silent=True)
    refresh_token = data.get("refresh_token") if isinstance(data, dict) else None
    if not isinstance(refresh_token, str) or not refresh_token.strip():
        return jsonify({"error": "A refresh token is required"}), 400

    try:
        auth_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY,
            options=client_options_for_api_key(SUPABASE_KEY),
        )
        auth_response = auth_client.auth.refresh_session(refresh_token.strip())
        session = auth_response.session
        user = auth_response.user
        if not session or not user:
            return jsonify({"error": "Session refresh failed. Please sign in again."}), 401

        profile_response = (
            get_admin_client()
            .table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, email, role, "
                "approval_status, specialization"
            )
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        profile = profile_response.data
        if not profile or profile.get("approval_status") != "approved":
            return jsonify({"error": "Approved staff profile not found"}), 403

        return jsonify({
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "staff": profile,
        }), 200
    except Exception as exc:
        # Do not log or return access/refresh token values.
        print("AUTH REFRESH ERROR:", type(exc).__name__)
        return jsonify({"error": "Session refresh failed. Please sign in again."}), 401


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
