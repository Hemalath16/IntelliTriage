from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import availability_label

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
        # Keep database details in the backend terminal, not in the browser response.
        print("NURSE DASHBOARD AUTH ERROR:", repr(exc))
        return None, None, (jsonify({"error": "Unable to verify nurse access"}), 500)


@nurse_dashboard_bp.get("/api/nurse/dashboard/overview")
def nurse_dashboard_overview():
    user, client, failure = _nurse_context()
    if failure:
        return failure

    warnings = []

    try:
        patient_count = (
            client.table("patients")
            .select("id", count="exact", head=True)
            .execute()
            .count or 0
        )
        visit_count = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .execute()
            .count or 0
        )

        facility_now = datetime.now(ZoneInfo("Asia/Kolkata"))
        day_start = facility_now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = facility_now.replace(hour=23, minute=59, second=59, microsecond=999999)
        today_count = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .gte("created_at", day_start.isoformat())
            .lte("created_at", day_end.isoformat())
            .execute()
            .count or 0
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
            patients_by_id = {
                str(row["id"]): row for row in (patient_result.data or [])
            }

        for visit in visits:
            visit["patient"] = patients_by_id.get(str(visit.get("patient_id")), {})

    except Exception as exc:
        print("NURSE DASHBOARD CORE OVERVIEW ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve nurse dashboard information"}), 500

    # Doctor availability is an optional operational feature. It is backed by
    # the nurse-routing migration and must not prevent patient/visit metrics
    # from rendering when that migration has not yet been applied.
    doctors = []
    availability_by_id = {}
    try:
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
        if doctor_ids:
            try:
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
            except Exception as exc:
                print("NURSE DASHBOARD DOCTOR AVAILABILITY WARNING:", repr(exc))
                warnings.append(
                    "Doctor availability is not available yet. Apply the "
                    "20261211_nurse_routing_availability.sql migration in Supabase "
                    "to enable this directory information. Patient and visit dashboard data remains available."
                )

        for doctor in doctors:
            status_record = availability_by_id.get(str(doctor["user_id"]))
            doctor["availability"] = {
                "status": availability_label(status_record),
                "expected_available_at": (status_record or {}).get("expected_available_at"),
                "reason": (status_record or {}).get("reason"),
                "updated_at": (status_record or {}).get("updated_at"),
            }

    except Exception as exc:
        print("NURSE DASHBOARD DOCTOR DIRECTORY WARNING:", repr(exc))
        warnings.append(
            "The approved doctor directory could not be loaded. Patient and visit dashboard data remains available."
        )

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
        "warnings": warnings,
        "clinical_support": {
            "triage_mode": "DRAFT_SHADOW_ONLY",
            "classification_enabled": False,
            "disease_prediction_enabled": False,
            "doctor_assignment_enabled": True,
            "requires_clinician_review": True,
        },
    }), 200
