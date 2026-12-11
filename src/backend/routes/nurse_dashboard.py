from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import availability_label, schedule_is_active

nurse_dashboard_bp = Blueprint("nurse_dashboard", __name__)


def _nurse_context():
    user, error = verify_user()
    if error:
        return None, None, (jsonify({"error": error}), 401)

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
        if role != "nurse":
            return None, None, (jsonify({"error": "Nurse dashboard access required"}), 403)

        profile_result = (
            client.table("staff_profiles")
            .select("approval_status")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        if (profile_result.data or {}).get("approval_status") != "approved":
            return None, None, (jsonify({"error": "Approved nurse profile not found"}), 403)
        return user, client, None
    except Exception as exc:
        print("NURSE DASHBOARD AUTH ERROR:", repr(exc))
        return None, None, (jsonify({"error": "Unable to verify nurse access"}), 500)


@nurse_dashboard_bp.get("/api/nurse/dashboard/overview")
def nurse_dashboard_overview():
    user, client, failure = _nurse_context()
    if failure:
        return failure

    try:
        patient_count = client.table("patients").select("id", count="exact", head=True).execute().count or 0
        visit_count = client.table("visits").select("id", count="exact", head=True).execute().count or 0

        facility_now = datetime.now(ZoneInfo("Asia/Kolkata"))
        day_start = facility_now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = facility_now.replace(hour=23, minute=59, second=59, microsecond=999999)
        today_count = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .gte("created_at", day_start.isoformat())
            .lte("created_at", day_end.isoformat())
            .execute().count or 0
        )

        visit_result = (
            client.table("visits")
            .select("id, patient_id, chief_complaint, visit_type, created_at")
            .order("created_at", desc=True)
            .limit(6)
            .execute()
        )
        visits = visit_result.data or []
        patient_ids = sorted({str(row["patient_id"]) for row in visits if row.get("patient_id")})
        patients_by_id = {}
        if patient_ids:
            patient_result = (
                client.table("patients")
                .select("id, patient_code, first_name, last_name")
                .in_("id", patient_ids)
                .execute()
            )
            patients_by_id = {str(row["id"]): row for row in (patient_result.data or [])}

        for visit in visits:
            visit["patient"] = patients_by_id.get(str(visit.get("patient_id")), {})

        doctor_result = (
            client.table("staff_profiles")
            .select("user_id, staff_code, full_name, qualification, specialization")
            .eq("role", "doctor")
            .eq("approval_status", "approved")
            .order("full_name")
            .execute()
        )
        doctors = doctor_result.data or []
        doctor_ids = [str(row["user_id"]) for row in doctors]
        availability_by_id = {}
        schedules_by_id = {}
        assignment_by_id = {}
        now_utc = datetime.now(timezone.utc)
        if doctor_ids:
            availability_result = (
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", doctor_ids)
                .execute()
            )
            availability_by_id = {
                str(row["doctor_user_id"]): row
                for row in (availability_result.data or [])
            }

            schedule_result = (
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .in_("doctor_user_id", doctor_ids)
                .eq("is_active", True)
                .execute()
            )
            for row in schedule_result.data or []:
                schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)

            assignment_result = (
                client.table("doctor_assignments")
                .select("doctor_user_id, assignment_status")
                .in_("doctor_user_id", doctor_ids)
                .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
                .execute()
            )
            for row in assignment_result.data or []:
                doctor_id = str(row["doctor_user_id"])
                current = assignment_by_id.get(doctor_id)
                if row.get("assignment_status") == "ACCEPTED" or current is None:
                    assignment_by_id[doctor_id] = row.get("assignment_status")

        for doctor in doctors:
            doctor_id = str(doctor["user_id"])
            status_record = availability_by_id.get(doctor_id)
            reported_status = availability_label(status_record)
            doctor_schedules = schedules_by_id.get(doctor_id, [])
            schedule_active = any(
                schedule_is_active(schedule, now_utc)
                for schedule in doctor_schedules
            )
            active_assignment = assignment_by_id.get(doctor_id)

            if active_assignment == "ACCEPTED":
                routing_status = "ASSIGNED"
                routing_note = "Doctor has accepted an active patient assignment."
            elif active_assignment == "REQUESTED":
                routing_status = "ASSIGNMENT_PENDING"
                routing_note = "A nurse assignment request is awaiting doctor response."
            elif reported_status != "AVAILABLE":
                routing_status = reported_status
                routing_note = (status_record or {}).get("reason") or "Doctor is not marked as currently available."
            elif schedule_active:
                routing_status = "AVAILABLE"
                routing_note = "Doctor is marked available and has an active duty schedule."
            elif doctor_schedules:
                routing_status = "OUTSIDE_SHIFT"
                routing_note = "Doctor is marked available but is outside the recorded active shift."
            else:
                routing_status = "NO_SCHEDULE"
                routing_note = "No active duty schedule is recorded."

            doctor["availability"] = {
                "status": reported_status,
                "routing_status": routing_status,
                "routing_note": routing_note,
                "schedule_active_now": schedule_active,
                "active_assignment_status": active_assignment,
                "expected_available_at": (status_record or {}).get("expected_available_at"),
                "reason": (status_record or {}).get("reason"),
                "updated_at": (status_record or {}).get("updated_at"),
            }

        return jsonify({
            "message": "Nurse dashboard overview retrieved successfully",
            "overview": {
                "total_patients": patient_count,
                "total_visits": visit_count,
                "today_visits": today_count,
                "today_visits_timezone": "Asia/Kolkata",
                "approved_doctors": len(doctors),
            },
            "recent_visits": visits,
            "doctors": doctors,
            "clinical_support": {
                "triage_mode": "DRAFT_SHADOW_ONLY",
                "classification_enabled": False,
                "disease_prediction_enabled": False,
                "doctor_assignment_enabled": True,
                "requires_clinician_review": True,
            },
        }), 200
    except Exception as exc:
        print("NURSE DASHBOARD OVERVIEW ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve nurse dashboard information"}), 500
