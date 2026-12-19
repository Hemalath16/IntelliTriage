"""Research-only sparse-symptom predictions integrated with existing visits.

This route uses the existing patients, visits, patient_symptoms and vital_signs
records. Vital signs are returned as clinician context only; this SymbiPredict
model was not trained with vital-sign inputs.
"""
from __future__ import annotations

import traceback
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client, get_authenticated_client
from services.auth_service import verify_user
from services.sparse_symptom_prediction_service import (
    get_sparse_model_metadata,
    predict_from_symptoms,
)

ml_demo_prediction_bp = Blueprint("ml_demo_prediction", __name__)


def _uuid(value: Any) -> str | None:
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _staff_context(allowed_roles: set[str]):
    """Authenticate a user and require an approved staff profile."""
    user, error = verify_user()
    if error:
        return None, None, None, (jsonify({"error": error}), 401)

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, None, None, (
            jsonify({"error": "Authentication token is required"}), 401
        )
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None, None, None, (
            jsonify({"error": "Authentication token is required"}), 401
        )

    try:
        admin = get_admin_client()
        role_row = (
            admin.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
            .data
            or []
        )
        role = str(role_row[0].get("role", "")).lower() if role_row else ""
        if role not in allowed_roles:
            return None, None, None, (
                jsonify({"error": "Your staff role is not authorized for this operation"}), 403
            )

        profiles = (
            admin.table("staff_profiles")
            .select("role, approval_status")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
            .data
            or []
        )
        if not profiles:
            return None, None, None, (
                jsonify({"error": "Approved staff profile not found"}), 403
            )
        profile = profiles[0]
        if str(profile.get("approval_status", "")).lower() != "approved":
            return None, None, None, (
                jsonify({"error": "An approved staff profile is required"}), 403
            )
        if str(profile.get("role", "")).lower() != role:
            return None, None, None, (
                jsonify({"error": "Staff profile role does not match the account role"}), 403
            )

        # Keep a user-scoped client available for any operation that needs RLS.
        user_client = get_authenticated_client(token)
        return user, role, (admin, user_client), None
    except Exception as exc:
        print("ML DEMO STAFF AUTH ERROR:", repr(exc))
        traceback.print_exc()
        return None, None, None, (
            jsonify({"error": "Unable to verify staff permissions"}), 500
        )


def _load_patient_visit(admin, patient_id: str, visit_id: str):
    patient_rows = (
        admin.table("patients")
        .select("id, patient_code, first_name, last_name, date_of_birth, gender")
        .eq("id", patient_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not patient_rows:
        return None, None, (jsonify({"error": "Patient not found"}), 404)

    visit_rows = (
        admin.table("visits")
        .select("id, patient_id, chief_complaint, visit_type, created_at")
        .eq("id", visit_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not visit_rows:
        return None, None, (jsonify({"error": "Visit not found"}), 404)
    if str(visit_rows[0].get("patient_id")) != patient_id:
        return None, None, (
            jsonify({"error": "Visit does not belong to the selected patient"}), 403
        )
    return patient_rows[0], visit_rows[0], None


def _latest_vitals(admin, visit_id: str) -> dict[str, Any] | None:
    rows = (
        admin.table("vital_signs")
        .select(
            "temperature, heart_rate, respiratory_rate, systolic_bp, "
            "diastolic_bp, oxygen_saturation, avpu, recorded_at"
        )
        .eq("visit_id", visit_id)
        .order("recorded_at", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    return rows[0] if rows else None


@ml_demo_prediction_bp.post("/api/ml-demo/predict")
def create_ml_demo_prediction():
    """Create a research prediction and persist an immutable input snapshot."""
    user, role, clients, failure = _staff_context({"nurse"})
    if failure:
        return failure
    admin, _user_client = clients

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A valid JSON request body is required"}), 400

    patient_id = _uuid(data.get("patient_id"))
    visit_id = _uuid(data.get("visit_id"))
    raw_assessment_id = data.get("assessment_id") or data.get("assessment_session_id")
    assessment_id = _uuid(raw_assessment_id) if raw_assessment_id else None
    if not patient_id or not visit_id:
        return jsonify({"error": "Valid patient_id and visit_id are required"}), 400
    if raw_assessment_id and not assessment_id:
        return jsonify({"error": "assessment_id must be a valid UUID"}), 400

    try:
        patient, visit, ownership_error = _load_patient_visit(admin, patient_id, visit_id)
        if ownership_error:
            return ownership_error

        session = None
        if assessment_id:
            session_rows = (
                admin.table("assessment_sessions")
                .select("id, patient_id, visit_id, session_status")
                .eq("id", assessment_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                .limit(1)
                .execute()
                .data
                or []
            )
            if session_rows:
                session = session_rows[0]
                if session.get("session_status") != "OPEN":
                    return jsonify({"error": "This assessment session is closed."}), 409
            else:
                # Keep compatibility with completed assessments created before
                # assessment_sessions was introduced.
                assessment_rows = (
                    admin.table("triage_assessments")
                    .select("id, patient_id, visit_id")
                    .eq("id", assessment_id)
                    .eq("patient_id", patient_id)
                    .eq("visit_id", visit_id)
                    .limit(1)
                    .execute()
                    .data
                    or []
                )
                if not assessment_rows:
                    return jsonify({
                        "error": "Assessment session does not belong to the selected patient and visit. Confirm the assessment-session migration is applied and retry."
                    }), 400

        symptom_rows = (
            admin.table("patient_symptoms")
            .select("symptom_name, description, duration, severity, onset_date, created_at")
            .eq("visit_id", visit_id)
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )
        if not symptom_rows:
            return jsonify({
                "error": "No saved symptom records were found for this visit. Record the patient's reported symptoms first.",
                "prediction_status": "NO_SAVED_SYMPTOMS",
            }), 409

        symptom_names = [
            row.get("symptom_name")
            for row in symptom_rows
            if isinstance(row.get("symptom_name"), str) and row.get("symptom_name").strip()
        ]
        chief_complaint = visit.get("chief_complaint") or ""

        prediction = predict_from_symptoms(chief_complaint, symptom_names)
        metadata = get_sparse_model_metadata()
        vitals = _latest_vitals(admin, visit_id)
        captured_at = datetime.now(timezone.utc).isoformat()

        # Exact prediction-time inputs are frozen here. Vital signs are retained
        # as context only because the active sparse model does not consume them.
        input_snapshot = {
            "snapshot_version": "intellitriage-prediction-input-snapshot-v1",
            "captured_at_utc": captured_at,
            "assessment_id": assessment_id,
            "visit_created_at": visit.get("created_at"),
            "model_inputs": {
                "chief_complaint": chief_complaint,
                "reported_symptom_names": symptom_names,
                "model_input_type": "symptom_names_only",
            },
            "symptom_records_at_prediction": [
                {
                    "symptom_name": row.get("symptom_name"),
                    "description": row.get("description"),
                    "duration": row.get("duration"),
                    "severity": row.get("severity"),
                    "onset_date": row.get("onset_date"),
                    "created_at": row.get("created_at"),
                }
                for row in symptom_rows
            ],
            "derived_model_features": {
                "recognized_symptoms": prediction.get("recognized_symptoms", []),
                "unmapped_symptoms": prediction.get("unmapped_symptoms", []),
            },
            "context_only_not_model_input": {
                "vital_signs": vitals,
                "note": "Vital signs were captured for audit/context and were not passed to this symptom-only model.",
            },
        }

        input_summary = {
            "chief_complaint": chief_complaint,
            "reported_symptom_names": symptom_names,
            "recognized_symptoms": prediction["recognized_symptoms"],
            "unmapped_symptoms": prediction["unmapped_symptoms"],
            "model_input_type": "symptom_names_only",
        }
        record = {
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_session_id": assessment_id if session else None,
            "created_by": str(user.id),
            "model_version": prediction["model_version"],
            "feature_schema_version": prediction["feature_schema_version"],
            "prediction_output": prediction["prediction_output"],
            "input_features": input_summary,
            "input_snapshot": input_snapshot,
            "input_snapshot_version": input_snapshot["snapshot_version"],
            "mode": "RESEARCH_ONLY",
            "score_type": prediction["score_type"],
        }
        saved_rows = (
            admin.table("disease_prediction_demo_results")
            .insert(record)
            .execute()
            .data
            or []
        )
        if not saved_rows:
            raise RuntimeError("The prediction was generated but no saved result was returned.")

        return jsonify({
            "message": "Research-only disease candidates generated and saved with a prediction-time input snapshot.",
            "saved_record": saved_rows[0],
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "assessment_session_id": assessment_id if session else None,
            "model_version": metadata["model_version"],
            "feature_schema_version": metadata["feature_schema_version"],
            "input_snapshot_version": input_snapshot["snapshot_version"],
            "mode": "RESEARCH_ONLY",
            "score_type": prediction["score_type"],
            "recognized_symptoms": prediction["recognized_symptoms"],
            "unmapped_symptoms": prediction["unmapped_symptoms"],
            "prediction_output": prediction["prediction_output"],
            "vital_signs_context": vitals,
            "notice": prediction["notice"],
            "limitations": prediction["limitations"],
        }), 201

    except ValueError as exc:
        return jsonify({
            "error": str(exc),
            "prediction_status": "INSUFFICIENT_OR_UNMAPPED_SYMPTOMS",
        }), 422
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc), "prediction_status": "MODEL_NOT_AVAILABLE"}), 503
    except Exception as exc:
        print("CREATE ML DEMO PREDICTION ERROR:", repr(exc))
        traceback.print_exc()
        error_text = str(exc).lower()
        error_code = str(getattr(exc, "code", "") or "").strip()
        if "assessment_sessions" in error_text and any(
            marker in error_text
            for marker in (
                "permission denied",
                "row-level security",
                "violates row-level security",
            )
        ):
            return jsonify({
                "error": (
                    "Flask cannot read assessment_sessions with its service-role key. "
                    "Apply the service_role SELECT grant from "
                    "20261218_create_assessment_sessions.sql, then restart Flask."
                ),
                "error_code": error_code or "ASSESSMENT_SESSION_PERMISSION_DENIED",
            }), 403
        if "assessment_sessions" in error_text and ("does not exist" in error_text or "schema cache" in error_text):
            return jsonify({
                "error": "Assessment-session database migration is not applied. Apply 20261218_create_assessment_sessions.sql first."
            }), 503
        if "input_snapshot" in error_text or "input_snapshot_version" in error_text:
            return jsonify({
                "error": "Prediction snapshot database migration is not applied. Apply 20261217_prediction_snapshot_exact_assignment_link.sql first."
            }), 503
        if "assessment_session_id" in error_text and any(
            marker in error_text
            for marker in ("does not exist", "schema cache", "could not find")
        ):
            return jsonify({
                "error": "Prediction session link is missing from Supabase. Apply 20261218_create_assessment_sessions.sql, then restart the backend."
            }), 503
        if any(marker in error_text for marker in ("permission denied", "row-level security", "violates row-level security")):
            return jsonify({
                "error": (
                    "Supabase rejected the prediction write. The prediction table and "
                    "service_role INSERT grant are present in this project. Restart Flask "
                    "from the updated IntelliTriage workspace so it loads the secret-key "
                    "header fix, and confirm its SUPABASE_URL and server key target this project."
                ),
                "error_code": error_code or "SUPABASE_PERMISSION_DENIED",
            }), 403
        if "disease_prediction_demo_results" in error_text and any(
            marker in error_text
            for marker in ("does not exist", "schema cache", "could not find")
        ):
            return jsonify({
                "error": "The research prediction results table is missing. Apply 20261212_create_disease_prediction_demo_results.sql, then the related prediction migrations."
            }), 503
        if error_code == "42703" or "column" in error_text and ("does not exist" in error_text or "schema cache" in error_text):
            return jsonify({
                "error": "The Supabase prediction schema is missing a required column. Apply the prediction migrations from src/backend/migrations in date order, then restart Flask."
            }), 503
        if error_code == "23503" or "foreign key constraint" in error_text:
            return jsonify({
                "error": "Prediction data references a patient, visit, staff account, or assessment session that is missing or does not match. Refresh the selection and verify the related records."
            }), 409

        message = str(getattr(exc, "message", "") or exc).strip()
        message = re.sub(
            r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
            "[record id]",
            message,
        )
        message = re.sub(r"\s+", " ", message)[:240]
        return jsonify({
            "error": f"Unable to save the research prediction. Backend detail: {message or 'check the Flask prediction error log'}",
            "error_code": error_code or "PREDICTION_SAVE_FAILED",
        }), 500


@ml_demo_prediction_bp.get("/api/ml-demo/predictions/latest")
def get_latest_ml_demo_prediction():
    """Restore the saved research prediction for the selected visit/session."""
    _user, _role, clients, failure = _staff_context({"nurse"})
    if failure:
        return failure
    admin, _user_client = clients

    patient_id = _uuid(request.args.get("patient_id"))
    visit_id = _uuid(request.args.get("visit_id"))
    raw_assessment_id = request.args.get("assessment_id") or request.args.get(
        "assessment_session_id"
    )
    assessment_id = _uuid(raw_assessment_id) if raw_assessment_id else None
    if not patient_id or not visit_id:
        return jsonify({"error": "Valid patient_id and visit_id are required"}), 400
    if raw_assessment_id and not assessment_id:
        return jsonify({"error": "assessment_id must be a valid UUID"}), 400

    try:
        _patient, _visit, ownership_error = _load_patient_visit(
            admin, patient_id, visit_id
        )
        if ownership_error:
            return ownership_error

        if assessment_id:
            session_rows = (
                admin.table("assessment_sessions")
                .select("id")
                .eq("id", assessment_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                .limit(1)
                .execute()
                .data
                or []
            )
            legacy_assessments = []
            if not session_rows:
                legacy_assessments = (
                    admin.table("triage_assessments")
                    .select("id")
                    .eq("id", assessment_id)
                    .eq("patient_id", patient_id)
                    .eq("visit_id", visit_id)
                    .limit(1)
                    .execute()
                    .data
                    or []
                )
            if not session_rows and not legacy_assessments:
                return jsonify({
                    "error": "Assessment session does not belong to the selected patient and visit."
                }), 400

        query = (
            admin.table("disease_prediction_demo_results")
            .select(
                "id, patient_id, visit_id, assessment_session_id, prediction_output, "
                "model_version, feature_schema_version, mode, score_type, created_at, "
                "input_snapshot"
            )
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .order("created_at", desc=True)
        )
        if assessment_id:
            # Prefer the explicit foreign key. The snapshot fallback restores
            # records created before assessment_session_id was added, while
            # still preventing a previous assessment's prediction from leaking
            # into the currently selected session.
            rows = query.limit(100).execute().data or []
            record = next((
                row for row in rows
                if str(row.get("assessment_session_id") or "") == assessment_id
                or str((row.get("input_snapshot") or {}).get("assessment_id") or "")
                == assessment_id
            ), None)
        else:
            rows = query.limit(1).execute().data or []
            record = rows[0] if rows else None

        if not record:
            return jsonify({"prediction": None}), 200

        # Do not return the private prediction-time symptom/vital snapshot from
        # this restore endpoint; the panel only needs candidate and model data.
        public_record = {
            key: record.get(key)
            for key in (
                "id", "patient_id", "visit_id", "assessment_session_id",
                "model_version", "feature_schema_version", "mode", "score_type",
                "created_at",
            )
        }
        return jsonify({
            "prediction": {
                **public_record,
                "saved_record": public_record,
                "prediction_output": record.get("prediction_output") or [],
            }
        }), 200
    except Exception as exc:
        print("GET LATEST ML DEMO PREDICTION ERROR:", repr(exc))
        traceback.print_exc()
        error_text = str(exc).lower()
        if "assessment_sessions" in error_text and (
            "does not exist" in error_text or "schema cache" in error_text
        ):
            return jsonify({
                "error": "Assessment-session database migration is not applied. Apply 20261218_create_assessment_sessions.sql first."
            }), 503
        return jsonify({"error": "Unable to restore the saved prediction for this visit."}), 500


@ml_demo_prediction_bp.get("/api/nurse/dashboard/ml-predictions")
def list_nurse_ml_predictions():
    user, role, clients, failure = _staff_context({"nurse"})
    if failure:
        return failure
    admin, _user_client = clients
    try:
        rows = (
            admin.table("disease_prediction_demo_results")
            .select(
                "id, patient_id, visit_id, model_version, feature_schema_version, "
                "prediction_output, mode, score_type, created_by, created_at"
            )
            .order("created_at", desc=True)
            .limit(100)
            .execute()
            .data
            or []
        )
        patient_ids = list({str(row["patient_id"]) for row in rows if row.get("patient_id")})
        visit_ids = list({str(row["visit_id"]) for row in rows if row.get("visit_id")})
        patients = {}
        visits = {}
        if patient_ids:
            patient_rows = (
                admin.table("patients")
                .select("id, patient_code, first_name, last_name")
                .in_("id", patient_ids)
                .execute()
                .data
                or []
            )
            patients = {str(row["id"]): row for row in patient_rows}
        if visit_ids:
            visit_rows = (
                admin.table("visits")
                .select("id, patient_id, chief_complaint, created_at")
                .in_("id", visit_ids)
                .execute()
                .data
                or []
            )
            visits = {str(row["id"]): row for row in visit_rows}

        result_ids = [str(row["id"]) for row in rows]
        feedback_history_by_prediction = {}
        if result_ids:
            feedback_rows = (
                admin.table("disease_prediction_feedback")
                .select(
                    "prediction_result_id, feedback_status, confirmed_diagnosis, "
                    "feedback_notes, assignment_id, doctor_user_id, created_at"
                )
                .in_("prediction_result_id", result_ids)
                .order("created_at", desc=True)
                .execute()
                .data
                or []
            )
            for item in feedback_rows:
                prediction_key = str(item["prediction_result_id"])
                feedback_history_by_prediction.setdefault(prediction_key, []).append(item)

        for row in rows:
            row["patient"] = patients.get(str(row.get("patient_id")), {})
            row["visit"] = visits.get(str(row.get("visit_id")), {})
            history = feedback_history_by_prediction.get(str(row["id"]), [])
            row["doctor_feedback_history"] = history
            # Backward-compatible latest-feedback field for existing nurse UI.
            row["doctor_feedback"] = history[0] if history else None

        return jsonify({"predictions": rows, "count": len(rows)}), 200
    except Exception as exc:
        print("LIST NURSE ML PREDICTIONS ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve nurse prediction history"}), 500


@ml_demo_prediction_bp.post("/api/ml-demo/assignments/<assignment_id>/prediction")
def link_prediction_to_assignment(assignment_id: str):
    """Bind a nurse-created assignment to the exact saved prediction that triggered it."""
    user, role, clients, failure = _staff_context({"nurse"})
    if failure:
        return failure
    admin, _user_client = clients

    assignment_id = _uuid(assignment_id)
    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    prediction_id = _uuid(data.get("prediction_result_id"))
    if not prediction_id:
        return jsonify({"error": "A valid prediction_result_id is required"}), 400

    try:
        assignment_rows = (
            admin.table("doctor_assignments")
            .select(
                "id, patient_id, visit_id, doctor_user_id, assigned_by, "
                "assignment_status, prediction_result_id"
            )
            .eq("id", assignment_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not assignment_rows:
            return jsonify({"error": "Assignment not found"}), 404
        assignment = assignment_rows[0]

        if str(assignment.get("assigned_by") or "") != str(user.id):
            return jsonify({"error": "Only the nurse who created this assignment can link its prediction"}), 403
        if assignment.get("assignment_status") not in {"REQUESTED", "ACCEPTED"}:
            return jsonify({"error": "Prediction can only be linked to a requested or accepted assignment"}), 409

        if assignment.get("prediction_result_id"):
            if str(assignment["prediction_result_id"]) == prediction_id:
                return jsonify({
                    "message": "This exact prediction is already linked to the assignment.",
                    "assignment": assignment,
                }), 200
            return jsonify({
                "error": "This assignment is already linked to a different prediction and cannot be relinked."
            }), 409

        prediction_rows = (
            admin.table("disease_prediction_demo_results")
            .select("id, patient_id, visit_id, model_version, input_snapshot_version")
            .eq("id", prediction_id)
            .eq("patient_id", str(assignment["patient_id"]))
            .eq("visit_id", str(assignment["visit_id"]))
            .limit(1)
            .execute()
            .data
            or []
        )
        if not prediction_rows:
            return jsonify({
                "error": "Prediction does not belong to the patient and visit in this assignment"
            }), 403

        updated_rows = (
            admin.table("doctor_assignments")
            .update({"prediction_result_id": prediction_id})
            .eq("id", assignment_id)
            .execute()
            .data
            or []
        )
        if not updated_rows:
            raise RuntimeError("Assignment prediction link was not saved")

        return jsonify({
            "message": "Exact prediction linked to the doctor assignment.",
            "assignment": updated_rows[0],
            "prediction": prediction_rows[0],
        }), 200

    except Exception as exc:
        print("LINK ASSIGNMENT PREDICTION ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({
            "error": "Unable to link the prediction. Confirm the Phase 4 database migration has been applied."
        }), 500


@ml_demo_prediction_bp.get("/api/ml-demo/assignments/<assignment_id>/prediction")
def get_assigned_doctor_prediction(assignment_id: str):
    user, role, clients, failure = _staff_context({"doctor"})
    if failure:
        return failure
    admin, _user_client = clients
    assignment_id = _uuid(assignment_id)
    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400
    try:
        assignment_rows = (
            admin.table("doctor_assignments")
            .select(
                "id, patient_id, visit_id, doctor_user_id, assignment_status, prediction_result_id"
            )
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .limit(1)
            .execute()
            .data
            or []
        )
        if not assignment_rows:
            return jsonify({"error": "Assignment not found for this doctor"}), 404
        assignment = assignment_rows[0]
        if assignment.get("assignment_status") not in {"ACCEPTED", "COMPLETED"}:
            return jsonify({"error": "Accept the assignment before viewing its prediction"}), 409

        prediction_id = assignment.get("prediction_result_id")
        if not prediction_id:
            return jsonify({
                "assignment": assignment,
                "prediction": None,
                "feedback_history": [],
                "message": "This assignment has no linked prediction snapshot. Ask the nurse who created it to complete the prediction link.",
            }), 200

        prediction_rows = (
            admin.table("disease_prediction_demo_results")
            .select(
                "id, patient_id, visit_id, model_version, feature_schema_version, "
                "prediction_output, input_features, input_snapshot, input_snapshot_version, "
                "mode, score_type, created_at"
            )
            .eq("id", str(prediction_id))
            .eq("patient_id", str(assignment["patient_id"]))
            .eq("visit_id", str(assignment["visit_id"]))
            .limit(1)
            .execute()
            .data
            or []
        )
        if not prediction_rows:
            return jsonify({
                "error": "The prediction linked to this assignment could not be found."
            }), 409

        prediction = prediction_rows[0]
        doctor_profile_rows = (
            admin.table("staff_profiles")
            .select("full_name")
            .eq("user_id", str(user.id))
            .eq("role", "doctor")
            .limit(1)
            .execute()
            .data
            or []
        )
        doctor_name = (
            doctor_profile_rows[0].get("full_name")
            if doctor_profile_rows
            else None
        ) or "Assigned doctor"
        feedback = (
            admin.table("disease_prediction_feedback")
            .select("id, feedback_status, confirmed_diagnosis, feedback_notes, created_at")
            .eq("prediction_result_id", str(prediction["id"]))
            .eq("assignment_id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )
        for item in feedback:
            item["doctor_name"] = doctor_name
        return jsonify({
            "assignment": assignment,
            "prediction": prediction,
            "feedback_history": feedback,
        }), 200
    except Exception as exc:
        print("GET ASSIGNED DOCTOR ML PREDICTION ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve assigned prediction"}), 500


@ml_demo_prediction_bp.post("/api/ml-demo/predictions/<prediction_id>/feedback")
def submit_disease_prediction_feedback(prediction_id: str):
    user, role, clients, failure = _staff_context({"doctor"})
    if failure:
        return failure
    admin, _user_client = clients
    prediction_id = _uuid(prediction_id)
    if not prediction_id:
        return jsonify({"error": "Invalid prediction ID"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    assignment_id = _uuid(data.get("assignment_id"))
    feedback_status = str(data.get("feedback_status", "")).upper().strip()
    confirmed_diagnosis = data.get("confirmed_diagnosis")
    feedback_notes = data.get("feedback_notes")
    if not assignment_id:
        return jsonify({"error": "Valid assignment_id is required"}), 400
    if feedback_status not in {"CORRECT", "PARTIALLY_CORRECT", "INCORRECT"}:
        return jsonify({"error": "feedback_status must be CORRECT, PARTIALLY_CORRECT or INCORRECT"}), 400
    if not isinstance(confirmed_diagnosis, str) or not confirmed_diagnosis.strip():
        return jsonify({"error": "A clinician-confirmed diagnosis is required for every feedback record"}), 400
    confirmed_diagnosis = confirmed_diagnosis.strip()
    if len(confirmed_diagnosis) > 250:
        return jsonify({"error": "Confirmed diagnosis must not exceed 250 characters"}), 400
    if feedback_notes is not None and not isinstance(feedback_notes, str):
        return jsonify({"error": "feedback_notes must be text"}), 400
    feedback_notes = feedback_notes.strip() if feedback_notes else None
    if feedback_status in {"PARTIALLY_CORRECT", "INCORRECT"} and not feedback_notes:
        return jsonify({"error": "Correction comments are required for partial or incorrect feedback"}), 400
    if feedback_notes and len(feedback_notes) > 2000:
        return jsonify({"error": "Feedback comments must not exceed 2000 characters"}), 400

    try:
        assignment_rows = (
            admin.table("doctor_assignments")
            .select("id, patient_id, visit_id, doctor_user_id, assignment_status, prediction_result_id")
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .limit(1)
            .execute()
            .data
            or []
        )
        if not assignment_rows:
            return jsonify({"error": "Assignment not found for this doctor"}), 404
        assignment = assignment_rows[0]
        if assignment.get("assignment_status") not in {"ACCEPTED", "COMPLETED"}:
            return jsonify({"error": "Accept the assignment before submitting prediction feedback"}), 409
        if not assignment.get("prediction_result_id"):
            return jsonify({"error": "This assignment has no linked prediction. Prediction feedback cannot be saved until the exact prediction is linked."}), 409
        if str(assignment.get("prediction_result_id")) != prediction_id:
            return jsonify({"error": "Feedback must reference the exact prediction linked to this assignment."}), 409

        prediction_rows = (
            admin.table("disease_prediction_demo_results")
            .select("id, patient_id, visit_id, prediction_output, model_version")
            .eq("id", prediction_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not prediction_rows:
            return jsonify({"error": "Prediction result not found"}), 404
        prediction = prediction_rows[0]
        if (
            str(prediction.get("patient_id")) != str(assignment.get("patient_id"))
            or str(prediction.get("visit_id")) != str(assignment.get("visit_id"))
        ):
            return jsonify({"error": "Prediction does not belong to this assigned patient visit"}), 403

        saved_rows = (
            admin.table("disease_prediction_feedback")
            .insert({
                "prediction_result_id": prediction_id,
                "patient_id": str(assignment["patient_id"]),
                "visit_id": str(assignment["visit_id"]),
                "assignment_id": assignment_id,
                "doctor_user_id": str(user.id),
                "feedback_status": feedback_status,
                "confirmed_diagnosis": str(confirmed_diagnosis).strip() if confirmed_diagnosis else None,
                "feedback_notes": str(feedback_notes).strip() if feedback_notes else None,
                "model_version": prediction.get("model_version"),
            })
            .execute()
            .data
            or []
        )
        if not saved_rows:
            raise RuntimeError("Doctor feedback was not returned after saving")
        return jsonify({"message": "Disease prediction feedback saved", "feedback": saved_rows[0]}), 201
    except Exception as exc:
        print("SUBMIT DISEASE PREDICTION FEEDBACK ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to save disease prediction feedback"}), 500


@ml_demo_prediction_bp.get("/api/doctor/dashboard/ml-predictions")
def list_doctor_ml_predictions():
    user, role, clients, failure = _staff_context({"doctor"})
    if failure:
        return failure
    admin, _user_client = clients
    try:
        assignments = (
            admin.table("doctor_assignments")
            .select(
                "id, patient_id, visit_id, speciality, department, assignment_status, "
                "prediction_result_id, created_at"
            )
            .eq("doctor_user_id", str(user.id))
            .in_("assignment_status", ["ACCEPTED", "COMPLETED"])
            .order("created_at", desc=True)
            .limit(100)
            .execute()
            .data
            or []
        )
        prediction_rows = []
        for assignment in assignments:
            prediction_id = assignment.get("prediction_result_id")
            if not prediction_id:
                continue

            results = (
                admin.table("disease_prediction_demo_results")
                .select(
                    "id, patient_id, visit_id, model_version, feature_schema_version, "
                    "prediction_output, input_snapshot, input_snapshot_version, mode, score_type, created_at"
                )
                .eq("id", str(prediction_id))
                .eq("patient_id", str(assignment["patient_id"]))
                .eq("visit_id", str(assignment["visit_id"]))
                .limit(1)
                .execute()
                .data
                or []
            )
            if not results:
                continue
            prediction = results[0]
            patient_rows = (
                admin.table("patients")
                .select("id, patient_code, first_name, last_name")
                .eq("id", str(assignment["patient_id"]))
                .limit(1)
                .execute()
                .data
                or []
            )
            visit_rows = (
                admin.table("visits")
                .select("id, chief_complaint, created_at")
                .eq("id", str(assignment["visit_id"]))
                .limit(1)
                .execute()
                .data
                or []
            )
            feedback_rows = (
                admin.table("disease_prediction_feedback")
                .select("feedback_status, confirmed_diagnosis, created_at")
                .eq("prediction_result_id", str(prediction["id"]))
                .eq("doctor_user_id", str(user.id))
                .order("created_at", desc=True)
                .limit(1)
                .execute()
                .data
                or []
            )
            prediction_rows.append({
                "assignment": assignment,
                "prediction": prediction,
                "patient": patient_rows[0] if patient_rows else {},
                "visit": visit_rows[0] if visit_rows else {},
                "doctor_feedback": feedback_rows[0] if feedback_rows else None,
            })
        return jsonify({"predictions": prediction_rows, "count": len(prediction_rows)}), 200
    except Exception as exc:
        print("LIST DOCTOR ML PREDICTIONS ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve doctor prediction dashboard"}), 500

