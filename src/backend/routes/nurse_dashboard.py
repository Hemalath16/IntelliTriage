
from datetime import datetime
from zoneinfo import ZoneInfo
import traceback

from flask import Blueprint, jsonify, request

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client
from services.triage_result_visibility_service import (
    CLASSIFICATION_ENABLED,
    is_approved_final_classification,
    prepare_triage_result_for_display,
)


nurse_dashboard_bp = Blueprint("nurse_dashboard", __name__)


def get_nurse_client():

    user, error = verify_user()

    if error:
        return None, None, (
            jsonify({"error": error}),
            401
        )

    auth_header = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        return None, None, (
            jsonify({"error": "Authentication token is required"}),
            401
        )

    token = auth_header.split(" ", 1)[1].strip()

    try:
        client = get_authenticated_client(token)

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
        )

        if not role_result.data:
            return None, None, (
                jsonify({"error": "User role not found"}),
                403
            )

        if role_result.data[0].get("role") != "nurse":
            return None, None, (
                jsonify({"error": "Nurse access required"}),
                403
            )

        return user, client, None

    except Exception as exc:
        print("NURSE DASHBOARD AUTH ERROR:", repr(exc))
        traceback.print_exc()

        return None, None, (
            jsonify({"error": "Unable to verify nurse access"}),
            500
        )


def attach_patient_and_visit(client, records):

    patient_ids = sorted({
        str(item["patient_id"])
        for item in records
        if item.get("patient_id")
    })

    visit_ids = sorted({
        str(item["visit_id"])
        for item in records
        if item.get("visit_id")
    })

    patients_by_id = {}
    visits_by_id = {}

    if patient_ids:
        result = (
            client.table("patients")
            .select("id, patient_code, first_name, last_name")
            .in_("id", patient_ids)
            .execute()
        )

        patients_by_id = {
            str(item["id"]): item
            for item in (result.data or [])
        }

    if visit_ids:
        result = (
            client.table("visits")
            .select(
                "id, patient_id, chief_complaint, "
                "visit_type, created_at"
            )
            .in_("id", visit_ids)
            .execute()
        )

        visits_by_id = {
            str(item["id"]): item
            for item in (result.data or [])
        }

    for item in records:
        item["patient"] = patients_by_id.get(
            str(item.get("patient_id")),
            {}
        )

        item["visit"] = visits_by_id.get(
            str(item.get("visit_id")),
            {}
        )

    return records


@nurse_dashboard_bp.get("/api/nurse/dashboard/overview")
def nurse_dashboard_overview():

    user, client, failure = get_nurse_client()

    if failure:
        return failure

    try:

        # --------------------------------------------------
        # PATIENT COUNT
        # --------------------------------------------------

        patient_count_result = (
            client.table("patients")
            .select("id", count="exact", head=True)
            .execute()
        )

        total_patients = patient_count_result.count or 0

        # --------------------------------------------------
        # VISIT COUNT
        # --------------------------------------------------

        visit_count_result = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .execute()
        )

        total_visits = visit_count_result.count or 0

        # --------------------------------------------------
        # TODAY'S VISITS
        # --------------------------------------------------

        now = datetime.now(ZoneInfo("Asia/Kolkata"))

        start = now.replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        end = now.replace(
            hour=23, minute=59, second=59, microsecond=999999
        )

        today_result = (
            client.table("visits")
            .select("id", count="exact", head=True)
            .gte("created_at", start.isoformat())
            .lte("created_at", end.isoformat())
            .execute()
        )

        today_visits = today_result.count or 0

        # --------------------------------------------------
        # RECENT VISITS
        # --------------------------------------------------

        recent_result = (
            client.table("visits")
            .select(
                "id, patient_id, chief_complaint, "
                "visit_type, created_at"
            )
            .order("created_at", desc=True)
            .limit(10)
            .execute()
        )

        recent_visits = recent_result.data or []

        recent_visits = attach_patient_and_visit(
            client,
            recent_visits
        )

        # --------------------------------------------------
        # EMERGENCY ASSESSMENTS
        # Use original urgency_level only.
        # Never select doctor_feedback or corrected_urgency.
        # --------------------------------------------------

        emergency_cases = []
        assessments_available = True
        assessment_message = (
            None if CLASSIFICATION_ENABLED else
            "Final triage classifications are hidden while clinical approval is pending."
        )

        try:
            if CLASSIFICATION_ENABLED:
                triage_result = (
                    client.table("triage_assessments")
                    .select("*")
                    .eq("urgency_level", "Emergency")
                    .order("created_at", desc=True)
                    .limit(50)
                    .execute()
                )

                emergency_cases = [
                    prepare_triage_result_for_display(row)
                    for row in (triage_result.data or [])
                    if is_approved_final_classification(row)
                ]
                emergency_cases = attach_patient_and_visit(
                    client,
                    emergency_cases
                )

        except Exception as exc:
            assessments_available = False
            assessment_message = str(exc)

            print("NURSE EMERGENCY QUERY ERROR:", repr(exc))

        # --------------------------------------------------
        # PATIENT-SPECIFIC MODEL PREDICTION RESULTS
        # --------------------------------------------------

        prediction_results = []
        predictions_available = True
        prediction_message = None

        try:
            prediction_result = (
                client.table("disease_prediction_demo_results")
                .select(
                    "id, patient_id, visit_id, assessment_session_id, "
                    "model_version, feature_schema_version, "
                    "prediction_output, mode, score_type, created_at"
                )
                .order("created_at", desc=True)
                .limit(100)
                .execute()
            )

            prediction_results = prediction_result.data or []

            prediction_results = attach_patient_and_visit(
                client,
                prediction_results
            )

        except Exception as exc:
            predictions_available = False
            prediction_message = str(exc)

            print("NURSE PREDICTION QUERY ERROR:", repr(exc))

        return jsonify({

            "message": "Nurse dashboard loaded successfully",

            "overview": {
                "total_patients": total_patients,
                "total_visits": total_visits,
                "today_visits": today_visits,
                "emergency_cases": (
                    len(emergency_cases)
                    if assessments_available
                    else None
                ),
                "total_predictions": (
                    len(prediction_results)
                    if predictions_available
                    else None
                ),
                "today_visits_timezone": "Asia/Kolkata",
            },

            "recent_visits": recent_visits,

            "emergency_cases": emergency_cases,

            "assessment_results": [
                {
                    **item,
                    "possible_conditions": item.get(
                        "prediction_output"
                    ),
                    "prediction_status": "AVAILABLE",
                }
                for item in prediction_results
            ],

            "assessments_available": assessments_available,
            "assessment_message": assessment_message,

            "predictions_available": predictions_available,
            "prediction_message": prediction_message,
            "clinical_classification_status": (
                "PENDING_CLINICAL_APPROVAL"
                if not CLASSIFICATION_ENABLED
                else "APPROVAL_REVIEW_REQUIRED"
            ),

        }), 200

    except Exception as exc:
        print("NURSE DASHBOARD OVERVIEW ERROR:", repr(exc))
        traceback.print_exc()

        return jsonify({
            "error": "Unable to retrieve nurse dashboard information",
            "detail": str(exc),
        }), 500
