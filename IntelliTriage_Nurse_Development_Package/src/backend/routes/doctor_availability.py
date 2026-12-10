from datetime import datetime, timezone
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import (
    ALLOWED_AVAILABILITY_STATUSES,
    availability_label,
    parse_expected_available_at,
)


doctor_availability_bp = Blueprint("doctor_availability", __name__)


def _context(allowed_roles):
    user, error = verify_user()
    if error:
        return None, None, None, (jsonify({"error": error}), 401)
    try:
        client = get_admin_client()
        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        role = (role_result.data or {}).get("role")
        if role not in allowed_roles:
            return None, None, None, (jsonify({"error": "Role is not authorized for this operation"}), 403)
        profile_result = (
            client.table("staff_profiles")
            .select("approval_status, role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        profile = profile_result.data or {}
        if profile.get("approval_status") != "approved":
            return None, None, None, (jsonify({"error": "Approved staff profile required"}), 403)
        return user, role, client, None
    except Exception as exc:
        print("DOCTOR AVAILABILITY AUTH ERROR:", repr(exc))
        return None, None, None, (jsonify({"error": "Unable to verify staff permissions"}), 500)


def _valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


@doctor_availability_bp.get("/api/doctor/availability/me")
def my_availability():
    user, role, client, failure = _context(["doctor"])
    if failure:
        return failure
    try:
        availability_result = (
            client.table("doctor_availability")
            .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
            .eq("doctor_user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        schedules_result = (
            client.table("doctor_schedules")
            .select("id, day_of_week, start_time, end_time, timezone, is_active")
            .eq("doctor_user_id", str(user.id))
            .order("day_of_week")
            .execute()
        )
        return jsonify({
            "availability": availability_result.data or {
                "availability_status": "STATUS_NOT_RECORDED",
                "expected_available_at": None,
                "reason": None,
            },
            "schedules": schedules_result.data or [],
        }), 200
    except Exception as exc:
        print("GET MY AVAILABILITY ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve doctor availability"}), 500


@doctor_availability_bp.patch("/api/doctor/availability/me")
def update_my_availability():
    user, role, client, failure = _context(["doctor"])
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    status = str(data.get("availability_status") or "").upper()
    if status not in ALLOWED_AVAILABILITY_STATUSES:
        return jsonify({"error": "Invalid availability_status"}), 400

    reason = data.get("reason")
    if reason is not None and not isinstance(reason, str):
        return jsonify({"error": "reason must be text"}), 400

    try:
        expected = parse_expected_available_at(data.get("expected_available_at"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if status in {"ON_BREAK", "BUSY", "LATE", "UNAVAILABLE"} and not expected:
        return jsonify({
            "error": "expected_available_at is required for this status"
        }), 400

    try:
        previous_result = (
            client.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        previous_status = (previous_result.data or {}).get("availability_status")
        now = datetime.now(timezone.utc).isoformat()
        row = {
            "doctor_user_id": str(user.id),
            "availability_status": status,
            "expected_available_at": expected,
            "reason": reason.strip() if isinstance(reason, str) and reason.strip() else None,
            "last_updated_by": str(user.id),
            "updated_at": now,
        }
        saved = client.table("doctor_availability").upsert(
            row, on_conflict="doctor_user_id"
        ).execute()

        client.table("doctor_availability_events").insert({
            "doctor_user_id": str(user.id),
            "previous_status": previous_status,
            "new_status": status,
            "expected_available_at": expected,
            "reason": row["reason"],
            "changed_by": str(user.id),
        }).execute()

        return jsonify({
            "message": "Availability updated successfully",
            "availability": (saved.data or [row])[0] if isinstance(saved.data, list) else (saved.data or row),
        }), 200
    except Exception as exc:
        print("UPDATE DOCTOR AVAILABILITY ERROR:", repr(exc))
        return jsonify({"error": "Unable to update doctor availability"}), 500


@doctor_availability_bp.get("/api/doctor/schedules/me")
def my_schedules():
    user, role, client, failure = _context(["doctor"])
    if failure:
        return failure
    try:
        result = (
            client.table("doctor_schedules")
            .select("id, day_of_week, start_time, end_time, timezone, is_active")
            .eq("doctor_user_id", str(user.id))
            .order("day_of_week")
            .execute()
        )
        return jsonify({"schedules": result.data or []}), 200
    except Exception as exc:
        print("GET DOCTOR SCHEDULES ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve doctor schedules"}), 500


@doctor_availability_bp.post("/api/doctor/schedules/me")
def create_my_schedule():
    user, role, client, failure = _context(["doctor"])
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400
    try:
        day = int(data.get("day_of_week"))
    except (ValueError, TypeError):
        return jsonify({"error": "day_of_week must be an integer from 0 to 6"}), 400
    if day < 0 or day > 6:
        return jsonify({"error": "day_of_week must be between 0 and 6"}), 400
    start = data.get("start_time")
    end = data.get("end_time")
    if not isinstance(start, str) or not isinstance(end, str):
        return jsonify({"error": "start_time and end_time are required"}), 400
    try:
        datetime.strptime(start, "%H:%M")
        datetime.strptime(end, "%H:%M")
    except ValueError:
        return jsonify({"error": "Times must use HH:MM format"}), 400
    if start == end:
        return jsonify({"error": "Start and end times cannot be equal"}), 400
    timezone_name = data.get("timezone") or "Asia/Kolkata"
    from services.doctor_availability_service import parse_timezone
    try:
        parse_timezone(timezone_name)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        result = client.table("doctor_schedules").insert({
            "doctor_user_id": str(user.id),
            "day_of_week": day,
            "start_time": start,
            "end_time": end,
            "timezone": timezone_name,
            "is_active": bool(data.get("is_active", True)),
            "created_by": str(user.id),
        }).execute()
        return jsonify({"message": "Schedule created successfully", "schedule": result.data or []}), 201
    except Exception as exc:
        print("CREATE DOCTOR SCHEDULE ERROR:", repr(exc))
        return jsonify({"error": "Unable to create doctor schedule"}), 500


@doctor_availability_bp.delete("/api/doctor/schedules/me/<schedule_id>")
def delete_my_schedule(schedule_id):
    user, role, client, failure = _context(["doctor"])
    if failure:
        return failure
    schedule_id = _valid_uuid(schedule_id)
    if not schedule_id:
        return jsonify({"error": "Invalid schedule ID"}), 400
    try:
        result = (
            client.table("doctor_schedules")
            .delete()
            .eq("id", schedule_id)
            .eq("doctor_user_id", str(user.id))
            .execute()
        )
        if not result.data:
            return jsonify({"error": "Schedule not found"}), 404
        return jsonify({"message": "Schedule removed"}), 200
    except Exception as exc:
        print("DELETE DOCTOR SCHEDULE ERROR:", repr(exc))
        return jsonify({"error": "Unable to remove doctor schedule"}), 500


@doctor_availability_bp.patch("/api/admin/doctors/<doctor_user_id>/availability")
def admin_update_doctor_availability(doctor_user_id):
    """Administrator override for documented attendance/break status.

    Use this when a doctor has not checked in and a facility administrator
    needs to record a verified late arrival or operational status.
    """
    admin_user, role, client, failure = _context(["admin"])
    if failure:
        return failure

    doctor_user_id = _valid_uuid(doctor_user_id)
    if not doctor_user_id:
        return jsonify({"error": "Invalid doctor user ID"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    status = str(data.get("availability_status") or "").upper()
    if status not in ALLOWED_AVAILABILITY_STATUSES:
        return jsonify({"error": "Invalid availability_status"}), 400
    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        return jsonify({"error": "An administrative reason is required"}), 400
    try:
        expected = parse_expected_available_at(data.get("expected_available_at"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if status in {"ON_BREAK", "BUSY", "LATE", "UNAVAILABLE"} and not expected:
        return jsonify({"error": "expected_available_at is required for this status"}), 400

    try:
        doctor = (
            client.table("staff_profiles")
            .select("user_id, role, approval_status")
            .eq("user_id", doctor_user_id)
            .maybe_single()
            .execute().data
        )
        if not doctor or doctor.get("role") != "doctor" or doctor.get("approval_status") != "approved":
            return jsonify({"error": "Approved doctor profile not found"}), 404

        previous = (
            client.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", doctor_user_id)
            .maybe_single().execute().data or {}
        ).get("availability_status")
        now = datetime.now(timezone.utc).isoformat()
        row = {
            "doctor_user_id": doctor_user_id,
            "availability_status": status,
            "expected_available_at": expected,
            "reason": reason.strip(),
            "last_updated_by": str(admin_user.id),
            "updated_at": now,
        }
        saved = client.table("doctor_availability").upsert(row, on_conflict="doctor_user_id").execute()
        client.table("doctor_availability_events").insert({
            "doctor_user_id": doctor_user_id,
            "previous_status": previous,
            "new_status": status,
            "expected_available_at": expected,
            "reason": reason.strip(),
            "changed_by": str(admin_user.id),
        }).execute()
        data_out = (saved.data or [row])[0] if isinstance(saved.data, list) else (saved.data or row)
        return jsonify({"message": "Doctor availability override recorded", "availability": data_out}), 200
    except Exception as exc:
        print("ADMIN DOCTOR AVAILABILITY OVERRIDE ERROR:", repr(exc))
        return jsonify({"error": "Unable to record administrator availability override"}), 500


@doctor_availability_bp.get("/api/admin/doctors/availability")
def admin_list_doctor_availability():
    admin_user, role, client, failure = _context(["admin"])
    if failure:
        return failure
    try:
        doctors_result = (
            client.table("staff_profiles")
            .select("user_id, staff_code, full_name, qualification, specialization")
            .eq("role", "doctor")
            .eq("approval_status", "approved")
            .order("full_name")
            .execute()
        )
        doctors = doctors_result.data or []
        ids = [str(row["user_id"]) for row in doctors]
        status_by_id = {}
        if ids:
            status_result = (
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", ids)
                .execute()
            )
            status_by_id = {str(row["doctor_user_id"]): row for row in (status_result.data or [])}
        for doctor in doctors:
            status = status_by_id.get(str(doctor["user_id"]))
            doctor["availability"] = status or {
                "availability_status": "STATUS_NOT_RECORDED",
                "expected_available_at": None,
                "reason": None,
            }
        return jsonify({"doctors": doctors}), 200
    except Exception as exc:
        print("ADMIN LIST DOCTOR AVAILABILITY ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve doctor availability"}), 500
