
from flask import Blueprint, jsonify, request

from services.auth_service import verify_user
from config.supabase_client import get_admin_client


admin_bp = Blueprint("admin", __name__)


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

        role_record = role_response.data

        if not role_record or role_record.get("role") != "admin":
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
# GET: ADMIN DASHBOARD OVERVIEW
# --------------------------------------------------

@admin_bp.route("/api/admin/overview", methods=["GET"])
def admin_overview():

    user, client, failure = _admin_context()

    if failure:
        return failure

    try:
        # Retrieve staff statistics independently.
        staff_response = (
            client.table("staff_profiles")
            .select("role, approval_status")
            .execute()
        )

        staff_rows = staff_response.data or []

        total_staff = len(staff_rows)

        overview = {
            "total_staff": total_staff,

            "approved_staff": sum(
                row.get("approval_status") == "approved"
                for row in staff_rows
            ),

            "pending_staff": sum(
                row.get("approval_status") == "pending"
                for row in staff_rows
            ),

            "administrators": sum(
                row.get("role") == "admin"
                for row in staff_rows
            ),

            "doctors": sum(
                row.get("role") == "doctor"
                for row in staff_rows
            ),

            "nurses": sum(
                row.get("role") == "nurse"
                for row in staff_rows
            ),

            "receptionists": sum(
                row.get("role") == "receptionist"
                for row in staff_rows
            ),

            "total_patients": None
        }

        warnings = []

        # Patient count must not prevent staff statistics
        # from being returned.
        try:
            patient_response = (
                client.table("patients")
                .select("id", count="exact", head=True)
                .execute()
            )

            overview["total_patients"] = (
                patient_response.count or 0
            )

        except Exception as exc:
            print("ADMIN PATIENT COUNT ERROR:", repr(exc))

            warnings.append(
                "Patient count unavailable. Check service_role SELECT permission on public.patients."
            )

        return jsonify({
            "message": "Administrator overview retrieved successfully",
            "overview": overview,
            "warnings": warnings
        }), 200

    except Exception as exc:
        print("ADMIN OVERVIEW ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve administrator overview"
        }), 500


# --------------------------------------------------
# GET: ADMIN REGISTERED PATIENTS
# Registration details only.
# --------------------------------------------------

@admin_bp.route("/api/admin/patients", methods=["GET"])
def admin_patients():

    user, client, failure = _admin_context()

    if failure:
        return failure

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

        records = result.data or []

        return jsonify({
            "message": "Patient records retrieved successfully",
            "patients": records,
            "total_patients": len(records)
        }), 200

    except Exception as exc:
        print("ADMIN PATIENT LIST ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve patient records"
        }), 500


# --------------------------------------------------
# GET: ADMIN SYSTEM ACTIVITY
# --------------------------------------------------

@admin_bp.route("/api/admin/activity", methods=["GET"])
def admin_activity():

    user, client, failure = _admin_context()

    if failure:
        return failure

    try:
        try:
            limit = int(request.args.get("limit", 50))
        except (ValueError, TypeError):
            limit = 50

        limit = max(1, min(limit, 100))

        result = (
            client.table("admin_audit_logs")
            .select(
                "id, actor_user_id, action, target_type, "
                "target_user_id, summary, metadata, created_at"
            )
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        records = result.data or []

        # Get staff profile details for activity actors.
        actor_ids = sorted({
            str(record["actor_user_id"])
            for record in records
            if record.get("actor_user_id")
        })

        profiles = {}

        if actor_ids:
            profile_response = (
                client.table("staff_profiles")
                .select(
                    "user_id, full_name, staff_code, role"
                )
                .in_("user_id", actor_ids)
                .execute()
            )

            profiles = {
                str(profile["user_id"]): profile
                for profile in (profile_response.data or [])
            }

        for record in records:
            actor_id = str(record.get("actor_user_id") or "")

            record["actor"] = profiles.get(actor_id, {})

        return jsonify({
            "message": "System activity retrieved successfully",
            "activities": records,
            "total": len(records)
        }), 200

    except Exception as exc:
        print("ADMIN ACTIVITY ERROR:", repr(exc))

        return jsonify({
            "error": (
                "Unable to retrieve system activity. "
                "Check that admin_audit_logs exists and service_role "
                "has SELECT permission."
            )
        }), 503
