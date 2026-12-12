
from datetime import datetime, timezone
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import (
    ALLOWED_AVAILABILITY_STATUSES,
    availability_label,
    parse_expected_available_at,
    parse_timezone,
)


doctor_availability_bp = Blueprint(
    "doctor_availability",
    __name__
)


# ==========================================================
# SAFE SUPABASE RESPONSE HELPERS
# ==========================================================

def _result_data(result, default=None):
    """
    Safely retrieve data from a Supabase response.

    Some database operations may return None.
    """

    if result is None:
        return default

    data = getattr(result, "data", None)

    if data is None:
        return default

    return data


def _context(allowed_roles):
    """
    Verify the logged-in user, role and staff approval.
    """

    user, error = verify_user()

    if error:
        return (
            None,
            None,
            None,
            (jsonify({"error": error}), 401)
        )

    try:
        client = get_admin_client()

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        role_data = _result_data(role_result, {})

        role = role_data.get("role")

        if role not in allowed_roles:
            return (
                None,
                None,
                None,
                (
                    jsonify({
                        "error": "Role is not authorized for this operation"
                    }),
                    403
                )
            )

        profile_result = (
            client.table("staff_profiles")
            .select("approval_status, role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        profile = _result_data(profile_result, {})

        if profile.get("approval_status") != "approved":
            return (
                None,
                None,
                None,
                (
                    jsonify({
                        "error": "Approved staff profile required"
                    }),
                    403
                )
            )

        if profile.get("role") not in allowed_roles:
            return (
                None,
                None,
                None,
                (
                    jsonify({
                        "error": "Staff profile role does not match"
                    }),
                    403
                )
            )

        return user, role, client, None

    except Exception as exc:
        print("DOCTOR AVAILABILITY AUTH ERROR:", repr(exc))

        return (
            None,
            None,
            None,
            (
                jsonify({
                    "error": "Unable to verify staff permissions"
                }),
                500
            )
        )


def _valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _availability_default():
    return {
        "availability_status": "STATUS_NOT_RECORDED",
        "expected_available_at": None,
        "reason": None,
        "updated_at": None,
    }


def _schedule_fields():
    return (
        "id, day_of_week, start_time, end_time, "
        "timezone, is_active"
    )


# ==========================================================
# GET MY AVAILABILITY
# ==========================================================

@doctor_availability_bp.get("/api/doctor/availability/me")
def my_availability():

    user, role, client, failure = _context(["doctor"])

    if failure:
        return failure

    try:
        doctor_id = str(user.id)

        print(
            "GET DOCTOR AVAILABILITY: Doctor ID =",
            doctor_id
        )

        availability_result = (
            client.table("doctor_availability")
            .select(
                "doctor_user_id, availability_status, "
                "expected_available_at, reason, updated_at"
            )
            .eq("doctor_user_id", doctor_id)
            .maybe_single()
            .execute()
        )

        availability_data = _result_data(
            availability_result,
            None
        )

        schedules_result = (
            client.table("doctor_schedules")
            .select(_schedule_fields())
            .eq("doctor_user_id", doctor_id)
            .order("day_of_week")
            .execute()
        )

        schedules_data = _result_data(
            schedules_result,
            []
        )

        if not isinstance(schedules_data, list):
            schedules_data = []

        return jsonify({
            "availability": (
                availability_data
                if isinstance(availability_data, dict)
                else _availability_default()
            ),
            "schedules": schedules_data,
        }), 200

    except Exception as exc:
        print(
            "GET MY AVAILABILITY ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": "Unable to retrieve doctor availability",
            "details": str(exc),
        }), 500


# ==========================================================
# UPDATE MY AVAILABILITY
# ==========================================================

@doctor_availability_bp.patch("/api/doctor/availability/me")
def update_my_availability():

    user, role, client, failure = _context(["doctor"])

    if failure:
        return failure

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "JSON request body is required"
        }), 400

    status = str(
        data.get("availability_status") or ""
    ).strip().upper()

    if status not in ALLOWED_AVAILABILITY_STATUSES:
        return jsonify({
            "error": "Invalid availability_status"
        }), 400

    reason = data.get("reason")

    if reason is not None and not isinstance(reason, str):
        return jsonify({
            "error": "reason must be text"
        }), 400

    try:
        expected = parse_expected_available_at(
            data.get("expected_available_at")
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if status in {
        "ON_BREAK",
        "BUSY",
        "LATE",
        "UNAVAILABLE"
    } and not expected:
        return jsonify({
            "error": (
                "expected_available_at is required "
                "for this status"
            )
        }), 400

    try:
        doctor_id = str(user.id)

        previous_result = (
            client.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", doctor_id)
            .maybe_single()
            .execute()
        )

        previous_data = _result_data(
            previous_result,
            {}
        )

        previous_status = previous_data.get(
            "availability_status"
        )

        now = datetime.now(timezone.utc).isoformat()

        cleaned_reason = (
            reason.strip()
            if isinstance(reason, str) and reason.strip()
            else None
        )

        row = {
            "doctor_user_id": doctor_id,
            "availability_status": status,
            "expected_available_at": expected,
            "reason": cleaned_reason,
            "last_updated_by": doctor_id,
            "updated_at": now,
        }

        saved = (
            client.table("doctor_availability")
            .upsert(
                row,
                on_conflict="doctor_user_id"
            )
            .execute()
        )

        saved_data = _result_data(saved, None)

        if isinstance(saved_data, list) and saved_data:
            availability = saved_data[0]
        elif isinstance(saved_data, dict):
            availability = saved_data
        else:
            availability = row

        event_result = (
            client.table("doctor_availability_events")
            .insert({
                "doctor_user_id": doctor_id,
                "previous_status": previous_status,
                "new_status": status,
                "expected_available_at": expected,
                "reason": cleaned_reason,
                "changed_by": doctor_id,
            })
            .execute()
        )

        if event_result is None:
            raise RuntimeError(
                "Availability event insert returned no response"
            )

        return jsonify({
            "message": "Availability updated successfully",
            "availability": availability,
        }), 200

    except Exception as exc:
        print(
            "UPDATE DOCTOR AVAILABILITY ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": "Unable to update doctor availability",
            "details": str(exc),
        }), 500


# ==========================================================
# GET MY WEEKLY SCHEDULES
# ==========================================================

@doctor_availability_bp.get("/api/doctor/schedules/me")
def my_schedules():

    user, role, client, failure = _context(["doctor"])

    if failure:
        return failure

    try:
        result = (
            client.table("doctor_schedules")
            .select(_schedule_fields())
            .eq("doctor_user_id", str(user.id))
            .order("day_of_week")
            .execute()
        )

        schedules = _result_data(result, [])

        return jsonify({
            "schedules": (
                schedules
                if isinstance(schedules, list)
                else []
            )
        }), 200

    except Exception as exc:
        print(
            "GET DOCTOR SCHEDULES ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": "Unable to retrieve doctor schedules",
            "details": str(exc),
        }), 500


# ==========================================================
# CREATE MY WEEKLY SCHEDULE
# ==========================================================

@doctor_availability_bp.post("/api/doctor/schedules/me")
def create_my_schedule():

    user, role, client, failure = _context(["doctor"])

    if failure:
        return failure

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "JSON request body is required"
        }), 400

    try:
        day = int(data.get("day_of_week"))
    except (ValueError, TypeError):
        return jsonify({
            "error": "day_of_week must be an integer from 0 to 6"
        }), 400

    if day < 0 or day > 6:
        return jsonify({
            "error": "day_of_week must be between 0 and 6"
        }), 400

    start = data.get("start_time")
    end = data.get("end_time")

    if not isinstance(start, str) or not isinstance(end, str):
        return jsonify({
            "error": "start_time and end_time are required"
        }), 400

    try:
        datetime.strptime(start, "%H:%M")
        datetime.strptime(end, "%H:%M")
    except ValueError:
        return jsonify({
            "error": "Times must use HH:MM format"
        }), 400

    if start == end:
        return jsonify({
            "error": "Start and end times cannot be equal"
        }), 400

    timezone_name = data.get("timezone") or "Asia/Kolkata"

    try:
        parse_timezone(timezone_name)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        result = (
            client.table("doctor_schedules")
            .insert({
                "doctor_user_id": str(user.id),
                "day_of_week": day,
                "start_time": start,
                "end_time": end,
                "timezone": timezone_name,
                "is_active": bool(
                    data.get("is_active", True)
                ),
                "created_by": str(user.id),
            })
            .execute()
        )

        schedule_data = _result_data(result, [])

        return jsonify({
            "message": "Schedule created successfully",
            "schedule": schedule_data or [],
        }), 201

    except Exception as exc:
        print(
            "CREATE DOCTOR SCHEDULE ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": "Unable to create doctor schedule",
            "details": str(exc),
        }), 500


# ==========================================================
# DELETE MY WEEKLY SCHEDULE
# ==========================================================

@doctor_availability_bp.delete(
    "/api/doctor/schedules/me/<schedule_id>"
)
def delete_my_schedule(schedule_id):

    user, role, client, failure = _context(["doctor"])

    if failure:
        return failure

    schedule_id = _valid_uuid(schedule_id)

    if not schedule_id:
        return jsonify({
            "error": "Invalid schedule ID"
        }), 400

    try:
        result = (
            client.table("doctor_schedules")
            .delete()
            .eq("id", schedule_id)
            .eq("doctor_user_id", str(user.id))
            .execute()
        )

        deleted_data = _result_data(result, [])

        if not deleted_data:
            return jsonify({
                "error": "Schedule not found"
            }), 404

        return jsonify({
            "message": "Schedule removed"
        }), 200

    except Exception as exc:
        print(
            "DELETE DOCTOR SCHEDULE ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": "Unable to remove doctor schedule",
            "details": str(exc),
        }), 500


# ==========================================================
# ADMIN: UPDATE A DOCTOR'S AVAILABILITY
# ==========================================================

@doctor_availability_bp.patch(
    "/api/admin/doctors/<doctor_user_id>/availability"
)
def admin_update_doctor_availability(doctor_user_id):
    """
    Administrator override for documented attendance
    or operational status.
    """

    admin_user, role, client, failure = _context(["admin"])

    if failure:
        return failure

    doctor_user_id = _valid_uuid(doctor_user_id)

    if not doctor_user_id:
        return jsonify({
            "error": "Invalid doctor user ID"
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "JSON request body is required"
        }), 400

    status = str(
        data.get("availability_status") or ""
    ).strip().upper()

    if status not in ALLOWED_AVAILABILITY_STATUSES:
        return jsonify({
            "error": "Invalid availability_status"
        }), 400

    reason = data.get("reason")

    if not isinstance(reason, str) or not reason.strip():
        return jsonify({
            "error": "An administrative reason is required"
        }), 400

    try:
        expected = parse_expected_available_at(
            data.get("expected_available_at")
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if status in {
        "ON_BREAK",
        "BUSY",
        "LATE",
        "UNAVAILABLE"
    } and not expected:
        return jsonify({
            "error": (
                "expected_available_at is required "
                "for this status"
            )
        }), 400

    try:
        doctor_result = (
            client.table("staff_profiles")
            .select("user_id, role, approval_status")
            .eq("user_id", doctor_user_id)
            .maybe_single()
            .execute()
        )

        doctor = _result_data(doctor_result, {})

        if (
            not doctor
            or doctor.get("role") != "doctor"
            or doctor.get("approval_status") != "approved"
        ):
            return jsonify({
                "error": "Approved doctor profile not found"
            }), 404

        previous_result = (
            client.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", doctor_user_id)
            .maybe_single()
            .execute()
        )

        previous_data = _result_data(
            previous_result,
            {}
        )

        previous_status = previous_data.get(
            "availability_status"
        )

        now = datetime.now(timezone.utc).isoformat()

        row = {
            "doctor_user_id": doctor_user_id,
            "availability_status": status,
            "expected_available_at": expected,
            "reason": reason.strip(),
            "last_updated_by": str(admin_user.id),
            "updated_at": now,
        }

        saved = (
            client.table("doctor_availability")
            .upsert(
                row,
                on_conflict="doctor_user_id"
            )
            .execute()
        )

        saved_data = _result_data(saved, None)

        if isinstance(saved_data, list) and saved_data:
            availability = saved_data[0]
        elif isinstance(saved_data, dict):
            availability = saved_data
        else:
            availability = row

        client.table("doctor_availability_events").insert({
            "doctor_user_id": doctor_user_id,
            "previous_status": previous_status,
            "new_status": status,
            "expected_available_at": expected,
            "reason": reason.strip(),
            "changed_by": str(admin_user.id),
        }).execute()

        return jsonify({
            "message": "Doctor availability override recorded",
            "availability": availability,
        }), 200

    except Exception as exc:
        print(
            "ADMIN DOCTOR AVAILABILITY OVERRIDE ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": (
                "Unable to record administrator "
                "availability override"
            ),
            "details": str(exc),
        }), 500


# ==========================================================
# ADMIN: LIST APPROVED DOCTORS AND THEIR AVAILABILITY
# ==========================================================

@doctor_availability_bp.get(
    "/api/admin/doctors/availability"
)
def admin_list_doctor_availability():

    admin_user, role, client, failure = _context(["admin"])

    if failure:
        return failure

    try:
        doctors_result = (
            client.table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, "
                "qualification, specialization"
            )
            .eq("role", "doctor")
            .eq("approval_status", "approved")
            .order("full_name")
            .execute()
        )

        doctors = _result_data(doctors_result, [])

        if not isinstance(doctors, list):
            doctors = []

        ids = [
            str(row["user_id"])
            for row in doctors
            if row.get("user_id")
        ]

        status_by_id = {}

        if ids:
            status_result = (
                client.table("doctor_availability")
                .select(
                    "doctor_user_id, availability_status, "
                    "expected_available_at, reason, updated_at"
                )
                .in_("doctor_user_id", ids)
                .execute()
            )

            statuses = _result_data(status_result, [])

            if isinstance(statuses, list):
                status_by_id = {
                    str(row["doctor_user_id"]): row
                    for row in statuses
                    if row.get("doctor_user_id")
                }

        for doctor in doctors:
            status = status_by_id.get(
                str(doctor["user_id"])
            )

            doctor["availability"] = (
                status
                if status
                else _availability_default()
            )

        return jsonify({
            "doctors": doctors
        }), 200

    except Exception as exc:
        print(
            "ADMIN LIST DOCTOR AVAILABILITY ERROR:",
            repr(exc)
        )

        return jsonify({
            "error": "Unable to retrieve doctor availability",
            "details": str(exc),
        }), 500
