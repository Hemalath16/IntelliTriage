
import uuid

from flask import Blueprint, request, jsonify

from services.staff_auth_service import (
    register_staff,
    register_admin
)

from services.auth_service import verify_user

from config.supabase_client import get_admin_client


staff_bp = Blueprint("staff", __name__)


# --------------------------------------------------
# ADMIN AUTHORIZATION
# --------------------------------------------------

def _admin_context():

    user, error = verify_user()

    if error:
        return None, None, (
            jsonify({"error": error}),
            401
        )

    try:
        client = get_admin_client()

        role_response = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        role = role_response.data

        if not role or role.get("role") != "admin":
            return None, None, (
                jsonify({
                    "error": "Administrator access required"
                }),
                403
            )

        return user, client, None

    except Exception as exc:
        print("ADMIN AUTH ERROR:", repr(exc))

        return None, None, (
            jsonify({
                "error": "Unable to verify administrator permissions"
            }),
            500
        )


# --------------------------------------------------
# AUDIT LOG HELPER
# --------------------------------------------------

def _write_admin_audit(
    client,
    actor_id,
    action,
    target_type,
    target_id=None,
    summary="",
    metadata=None
):
    """
    Record administrative events.

    An audit logging failure must not reverse an
    already successful staff registration or approval.
    """

    try:
        client.table("admin_audit_logs").insert({
            "actor_user_id": (
                str(actor_id) if actor_id else None
            ),

            "action": action,
            "target_type": target_type,

            "target_user_id": (
                str(target_id) if target_id else None
            ),

            "summary": summary,
            "metadata": metadata or {}
        }).execute()

    except Exception as exc:
        print("ADMIN AUDIT LOG ERROR:", repr(exc))


# --------------------------------------------------
# POST: STAFF REGISTRATION
# --------------------------------------------------

@staff_bp.route(
    "/api/staff/register",
    methods=["POST"]
)
def staff_registration():

    result, error = register_staff(
        request.get_json(silent=True)
    )

    if error:
        return jsonify({"error": error}), 400

    # Record a successful new application.
    try:
        client = get_admin_client()

        profile_response = (
            client.table("staff_profiles")
            .select("role")
            .eq("user_id", result["user_id"])
            .maybe_single()
            .execute()
        )

        role = (
            profile_response.data or {}
        ).get("role", "staff")

        _write_admin_audit(
            client=client,
            actor_id=result["user_id"],
            action="STAFF_REGISTERED",
            target_type="staff_profile",
            target_id=result["user_id"],
            summary=f"A {role} registration was submitted for approval.",
            metadata={"role": role}
        )

    except Exception as exc:
        print("STAFF REGISTRATION AUDIT ERROR:", repr(exc))

    return jsonify(result), 201


# --------------------------------------------------
# POST: INITIAL ADMIN REGISTRATION
# --------------------------------------------------

@staff_bp.route(
    "/api/staff/register-admin",
    methods=["POST"]
)
def admin_registration():

    result, error = register_admin(
        request.get_json(silent=True)
    )

    if error:
        return jsonify({"error": error}), 400

    return jsonify(result), 201


# --------------------------------------------------
# GET: PENDING STAFF
# --------------------------------------------------

@staff_bp.route(
    "/api/staff/pending",
    methods=["GET"]
)
def pending_staff():

    user, client, failure = _admin_context()

    if failure:
        return failure

    try:
        result = (
            client.table("staff_profiles")
            .select(
                "user_id, full_name, email, phone, role, "
                "qualification, professional_registration_number, "
                "specialization, approval_status, created_at"
            )
            .eq("approval_status", "pending")
            .order("created_at", desc=False)
            .execute()
        )

        return jsonify({
            "pending_staff": result.data or []
        }), 200

    except Exception as exc:
        print("PENDING STAFF ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve pending staff"
        }), 500


# --------------------------------------------------
# POST: APPROVE STAFF
# --------------------------------------------------

@staff_bp.route(
    "/api/staff/<user_id>/approve",
    methods=["POST"]
)
def approve_staff(user_id):

    try:
        user_id = str(uuid.UUID(str(user_id)))

    except (ValueError, TypeError, AttributeError):
        return jsonify({
            "error": "Invalid staff user ID"
        }), 400

    user, client, failure = _admin_context()

    if failure:
        return failure

    try:
        target_response = (
            client.table("staff_profiles")
            .select(
                "full_name, role, approval_status"
            )
            .eq("user_id", user_id)
            .maybe_single()
            .execute()
        )

        target = target_response.data

        if not target:
            return jsonify({
                "error": "Staff profile not found"
            }), 404

        if target.get("approval_status") != "pending":
            return jsonify({
                "error": "This staff application is not pending approval"
            }), 409

        result = client.rpc(
            "approve_staff_profile",
            {
                "target_user_id": user_id,
                "approving_admin_id": str(user.id)
            }
        ).execute()

        staff_code = result.data

        # Record the administrator who approved the account.
        _write_admin_audit(
            client=client,
            actor_id=user.id,
            action="STAFF_APPROVED",
            target_type="staff_profile",
            target_id=user_id,
            summary=(
                f"{target.get('full_name') or 'Staff member'} "
                f"({target.get('role') or 'staff'}) was approved."
            ),
            metadata={
                "staff_code": staff_code,
                "role": target.get("role")
            }
        )

        return jsonify({
            "message": "Staff approved successfully",
            "staff_code": staff_code
        }), 200

    except Exception as exc:
        print("STAFF APPROVAL ERROR:", repr(exc))

        return jsonify({
            "error": (
                "Staff approval failed. "
                "Check pending status and database function."
            )
        }), 400


# --------------------------------------------------
# GET: ALL STAFF
# --------------------------------------------------

@staff_bp.route(
    "/api/staff/all",
    methods=["GET"]
)
def all_staff():

    user, client, failure = _admin_context()

    if failure:
        return failure

    try:
        result = (
            client.table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, email, phone, "
                "role, qualification, professional_registration_number, "
                "specialization, approval_status, created_at, approved_at"
            )
            .order("created_at", desc=True)
            .execute()
        )

        records = result.data or []

        return jsonify({
            "message": "Staff records retrieved successfully",
            "total_staff": len(records),
            "staff": records
        }), 200

    except Exception as exc:
        print("ALL STAFF ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve staff records"
        }), 500
