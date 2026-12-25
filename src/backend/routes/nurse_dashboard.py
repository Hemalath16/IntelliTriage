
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


def keep_records_for_existing_assessment_sessions(client, records):
    """Keep only records whose patient, visit, and session IDs agree."""
    session_ids = sorted({
        str(item.get("assessment_session_id") or item.get("id"))
        for item in records
        if item.get("assessment_session_id") or item.get("id")
    })
    if not session_ids:
        return []
    sessions = (
        client.table("assessment_sessions")
        .select("id, patient_id, visit_id")
        .in_("id", session_ids)
        .execute()
        .data or []
    )
    sessions_by_id = {str(row.get("id")): row for row in sessions if row.get("id")}
    valid = []
    for item in records:
        session_id = str(item.get("assessment_session_id") or item.get("id") or "")
        session = sessions_by_id.get(session_id)
        if not session:
            continue
        if (
            str(session.get("patient_id")) != str(item.get("patient_id"))
            or str(session.get("visit_id")) != str(item.get("visit_id"))
        ):
            continue
        item["assessment_session_id"] = session_id
        valid.append(item)
    attached = attach_patient_and_visit(client, valid)
    return [
        item for item in attached
        if item.get("patient", {}).get("id") == item.get("patient_id")
        and item.get("visit", {}).get("patient_id") == item.get("patient_id")
    ]


def attach_assignment_status(client, records):
    """Attach assignments only when all three patient/visit/session IDs match."""
    session_ids = sorted({str(item.get("assessment_session_id")) for item in records if item.get("assessment_session_id")})
    if not session_ids:
        for item in records:
            item["assignments"] = []
        return records
    assignments = (
        client.table("doctor_assignments")
        .select("id, patient_id, visit_id, assessment_session_id, doctor_user_id, assignment_status, created_at")
        .in_("assessment_session_id", session_ids)
        .order("created_at", desc=True)
        .execute()
        .data or []
    )
    doctor_ids = sorted({str(row.get("doctor_user_id")) for row in assignments if row.get("doctor_user_id")})
    doctors_by_id = {}
    if doctor_ids:
        doctors = (
            client.table("staff_profiles")
            .select("user_id, full_name, staff_code")
            .in_("user_id", doctor_ids)
            .execute()
            .data or []
        )
        doctors_by_id = {str(row.get("user_id")): row for row in doctors if row.get("user_id")}
    for item in records:
        matches = [
            row for row in assignments
            if str(row.get("assessment_session_id")) == str(item.get("assessment_session_id"))
            and str(row.get("patient_id")) == str(item.get("patient_id"))
            and str(row.get("visit_id")) == str(item.get("visit_id"))
        ]
        item["assignments"] = [
            {**row, "doctor": doctors_by_id.get(str(row.get("doctor_user_id")))}
            for row in matches
        ]
    return records


def provisional_emergency_rows(client):
    """Return separate, explicitly unapproved RED findings from saved traces."""
    traces = (
        client.table("clinical_triage_result_traces")
        .select("trace_id, patient_id, visit_id, assessment_session_id, evaluator_status, evaluator_result, evaluated_at")
        .eq("evaluator_status", "awaiting_clinical_approval")
        .order("evaluated_at", desc=True)
        .limit(100)
        .execute()
        .data or []
    )
    latest_by_session = {}
    for trace in traces:
        session_id = str(trace.get("assessment_session_id") or "")
        result = trace.get("evaluator_result") if isinstance(trace.get("evaluator_result"), dict) else {}
        provisional = result.get("provisional_triage") if isinstance(result.get("provisional_triage"), dict) else {}
        if (
            not session_id
            or str(provisional.get("category") or "").upper() != "RED"
            or str(provisional.get("classification_status") or "").upper() != "PROVISIONAL"
            or str(provisional.get("clinical_approval_status") or "").upper() != "PENDING"
            or provisional.get("classification_enabled") is not False
            or session_id in latest_by_session
        ):
            continue
        latest_by_session[session_id] = {
            "id": trace.get("trace_id"),
            "patient_id": trace.get("patient_id"),
            "visit_id": trace.get("visit_id"),
            "assessment_session_id": session_id,
            "created_at": trace.get("evaluated_at"),
            "provisional_category": "RED",
            "provisional_urgency": provisional.get("urgency_description"),
            "classification_status": "PROVISIONAL",
            "clinical_approval_status": "PENDING",
            "requires_clinician_review": True,
            "classification_notice": provisional.get("disclaimer"),
        }
    rows = keep_records_for_existing_assessment_sessions(client, list(latest_by_session.values()))
    return attach_assignment_status(client, rows)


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
                    .in_("urgency_level", ["Emergency", "RED"])
                    .order("created_at", desc=True)
                    .limit(50)
                    .execute()
                )

                approved_rows = []
                for row in (triage_result.data or []):
                    if not is_approved_final_classification(row):
                        continue
                    item = prepare_triage_result_for_display(row)
                    # This application saves triage_assessments.id as the
                    # assessment-session UUID; validate it against that row.
                    item["assessment_session_id"] = row.get("assessment_session_id") or row.get("id")
                    approved_rows.append(item)
                emergency_cases = keep_records_for_existing_assessment_sessions(client, approved_rows)
                emergency_cases = attach_assignment_status(client, emergency_cases)

        except Exception as exc:
            assessments_available = False
            assessment_message = str(exc)

            print("NURSE EMERGENCY QUERY ERROR:", repr(exc))

        provisional_emergency_cases = []
        provisional_emergency_cases_available = True
        provisional_emergency_cases_message = None
        try:
            provisional_emergency_cases = provisional_emergency_rows(client)
        except Exception as exc:
            provisional_emergency_cases_available = False
            provisional_emergency_cases_message = str(exc)
            print("NURSE PROVISIONAL EMERGENCY QUERY ERROR:", repr(exc))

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
            "provisional_emergency_cases": provisional_emergency_cases,
            "provisional_emergency_cases_available": provisional_emergency_cases_available,
            "provisional_emergency_cases_message": provisional_emergency_cases_message,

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
