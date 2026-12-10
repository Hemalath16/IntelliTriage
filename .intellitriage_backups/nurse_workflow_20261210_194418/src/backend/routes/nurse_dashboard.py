
from datetime import datetime, timezone

from flask import Blueprint, jsonify

from services.auth_service import verify_user
from config.supabase_client import get_admin_client


nurse_dashboard_bp = Blueprint(
    "nurse_dashboard",
    __name__
)


def _nurse_context():
    """
    Verify the logged-in user is an approved nurse.

    The service-role client is used only after checking
    the authenticated user's role on the backend.
    """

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

        if not role_record or role_record.get("role") != "nurse":
            return None, None, (
                jsonify({
                    "error": "Nurse dashboard access required"
                }),
                403
            )

        profile_response = (
            client.table("staff_profiles")
            .select("full_name, staff_code, approval_status")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        profile = profile_response.data

        if not profile or profile.get("approval_status") != "approved":
            return None, None, (
                jsonify({
                    "error": "Approved nurse profile not found"
                }),
                403
            )

        return user, client, None

    except Exception as exc:
        print("NURSE DASHBOARD AUTH ERROR:", repr(exc))

        return None, None, (
            jsonify({
                "error": "Unable to verify nurse dashboard access"
            }),
            500
        )


@nurse_dashboard_bp.route(
    "/api/nurse/dashboard/overview",
    methods=["GET"]
)
def nurse_dashboard_overview():

    user, client, failure = _nurse_context()

    if failure:
        return failure

    try:
        # ------------------------------------------
        # PATIENT COUNT
        # ------------------------------------------

        patient_response = (
            client.table("patients")
            .select("id", count="exact", head=True)
            .execute()
        )

        total_patients = patient_response.count or 0

        # ------------------------------------------
        # VISIT COUNT
        # ------------------------------------------

        visit_response = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .execute()
        )

        total_visits = visit_response.count or 0

        # ------------------------------------------
        # TODAY'S VISITS - UTC
        # ------------------------------------------

        now = datetime.now(timezone.utc)

        day_start = now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        day_end = day_start.replace(
            hour=23,
            minute=59,
            second=59,
            microsecond=999999
        )

        today_response = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .gte("created_at", day_start.isoformat())
            .lte("created_at", day_end.isoformat())
            .execute()
        )

        today_visits = today_response.count or 0

        # ------------------------------------------
        # RECENT VISITS
        # ------------------------------------------

        recent_response = (
            client.table("visits")
            .select(
                "id, patient_id, chief_complaint, "
                "visit_type, created_at"
            )
            .order("created_at", desc=True)
            .limit(5)
            .execute()
        )

        recent_visits = recent_response.data or []

        patient_ids = sorted({
            str(item["patient_id"])
            for item in recent_visits
            if item.get("patient_id")
        })

        patient_lookup = {}

        if patient_ids:
            patients_response = (
                client.table("patients")
                .select(
                    "id, patient_code, first_name, last_name"
                )
                .in_("id", patient_ids)
                .execute()
            )

            patient_lookup = {
                str(patient["id"]): patient
                for patient in (patients_response.data or [])
            }

        for visit in recent_visits:
            patient = patient_lookup.get(
                str(visit.get("patient_id")),
                {}
            )

            visit["patient"] = {
                "id": patient.get("id"),
                "patient_code": patient.get("patient_code"),
                "first_name": patient.get("first_name"),
                "last_name": patient.get("last_name"),
            }

        # ------------------------------------------
        # APPROVED DOCTOR DIRECTORY
        # ------------------------------------------

        doctor_response = (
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

        doctors = doctor_response.data or []

        overview = {
            "total_patients": total_patients,
            "total_visits": total_visits,
            "today_visits": today_visits,
            "approved_doctors": len(doctors),
        }

        return jsonify({
            "message": "Nurse dashboard overview retrieved successfully",
            "overview": overview,
            "recent_visits": recent_visits,
            "doctors": doctors,

            "clinical_support": {
                "triage_mode": "DRAFT_SHADOW_ONLY",
                "classification_enabled": False,
                "disease_prediction_enabled": False,
                "doctor_assignment_enabled": False,
                "requires_clinician_review": True
            }

        }), 200

    except Exception as exc:
        print("NURSE DASHBOARD OVERVIEW ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve nurse dashboard information"
        }), 500
