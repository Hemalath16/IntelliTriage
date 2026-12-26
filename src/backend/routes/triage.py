from datetime import date, datetime, timezone
import logging
import re
from flask import Blueprint, request, jsonify, current_app
from uuid import UUID, uuid4
import re

from services.auth_service import verify_user
from config.supabase_client import get_admin_client, get_authenticated_client
from services.triage_engine_service import (
    run_triage_engine,
    validate_engine_output
)

from services.clinical_observation_contract_service import (
    build_current_observation_snapshot_from_database_rows,
)
from services.triage_result_visibility_service import (
    CLASSIFICATION_ENABLED,
    prepare_triage_result_for_display,
)
from services.clinical_triage_ruleset_service import (
    valid_approval, load_active_approved_ruleset,
    evaluate_with_approved_ruleset,
)
from services.assessment_session_context_service import find_assessment_session

triage_bp = Blueprint("triage", __name__)
logger = logging.getLogger(__name__)


def _safe_exception_message(error):
    """Keep useful backend diagnostics while removing credentials and record IDs."""
    message = str(error)
    message = re.sub(r"https?://\S+", "[URL REDACTED]", message, flags=re.IGNORECASE)
    message = re.sub(r"Bearer\s+\S+", "Bearer [REDACTED]", message, flags=re.IGNORECASE)
    message = re.sub(r"(?i)(password|secret|api[_-]?key|token)\s*[:=]\s*[^,\s]+", r"\1=[REDACTED]", message)
    message = re.sub(r"(?:sb_secret_|eyJ)[A-Za-z0-9._-]+", "[CREDENTIAL REDACTED]", message)
    message = re.sub(
        r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b",
        "[UUID REDACTED]",
        message,
    )
    return message[:1000]


def _triage_diagnostic(request_id, stage, error, status_code, service_role_initialized=False, trace_insert_succeeded=False):
    current_app.logger.error(
        "clinical_triage_saved_record_failure request_id=%s route=evaluate-from-records "
        "stage=%s exception_type=%s exception_message=%s http_status=%s "
        "service_role_client_initialized=%s trace_insert_succeeded=%s",
        request_id,
        stage,
        type(error).__name__,
        _safe_exception_message(error),
        status_code,
        service_role_initialized,
        trace_insert_succeeded,
    )


def _triage_reviewer(user, client):
    role = (client.table("user_roles").select("role").eq("user_id", str(user.id)).maybe_single().execute().data or {}).get("role")
    profile = (client.table("staff_profiles").select("role, approval_status").eq("user_id", str(user.id)).maybe_single().execute().data or {})
    return role == "doctor" and profile.get("role") == "doctor" and profile.get("approval_status") == "approved"


@triage_bp.get("/api/triage/rulesets")
def list_clinical_triage_rulesets():
    user, error = verify_user()
    if error: return jsonify({"error": error}), 401
    try:
        client = get_admin_client()
        if not _triage_reviewer(user, client): return jsonify({"error": "Approved doctor reviewer required"}), 403
        rows = client.table("clinical_triage_rulesets").select("ruleset_id, protocol_name, protocol_version, status, approval_reference, approved_by, approved_at, is_active, protocol_source, created_at, updated_at").order("created_at", desc=True).execute().data or []
        return jsonify({"rulesets": rows}), 200
    except Exception as exc:
        print("TRIAGE RULESET LIST ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve triage rulesets"}), 500


@triage_bp.post("/api/triage/rulesets/<ruleset_id>/approve")
def approve_clinical_triage_ruleset(ruleset_id):
    user, error = verify_user()
    if error: return jsonify({"error": error}), 401
    data = request.get_json(silent=True) or {}
    reference = data.get("approval_reference")
    if not isinstance(reference, str) or not reference.strip() or data.get("clinical_review_confirmed") is not True:
        return jsonify({"error": "Explicit clinical review confirmation and approval_reference are required"}), 400
    try:
        client = get_admin_client()
        if not _triage_reviewer(user, client): return jsonify({"error": "Approved doctor reviewer required"}), 403
        rows = client.table("clinical_triage_rulesets").select("*").eq("ruleset_id", ruleset_id).limit(1).execute().data or []
        if not rows: return jsonify({"error": "Ruleset version not found"}), 404
        record = rows[0]
        if record.get("status") != "PENDING_REVIEW": return jsonify({"error": "Only a pending ruleset version can be approved"}), 409
        if not record.get("protocol_name") or not record.get("protocol_version") or not record.get("protocol_source") or not isinstance(record.get("ruleset_payload"), dict) or not record["ruleset_payload"]:
            return jsonify({"error": "Ruleset version or payload is incomplete"}), 409
        approved_at = datetime.now(timezone.utc).isoformat()
        saved = client.rpc("approve_clinical_triage_ruleset", {
            "p_ruleset_id": ruleset_id, "p_actor_id": str(user.id),
            "p_approval_reference": reference.strip(), "p_approved_at": approved_at,
        }).execute().data
        return jsonify({"ruleset": saved, "message":"Approval recorded; activation remains a separate action"}), 200
    except Exception as exc:
        print("TRIAGE RULESET APPROVAL ERROR:", repr(exc))
        return jsonify({"error": "Unable to approve triage ruleset"}), 500


@triage_bp.post("/api/triage/rulesets/<ruleset_id>/activate")
def activate_clinical_triage_ruleset(ruleset_id):
    user, error = verify_user()
    if error: return jsonify({"error": error}), 401
    try:
        client = get_admin_client()
        if not _triage_reviewer(user, client): return jsonify({"error": "Approved doctor reviewer required"}), 403
        rows = client.table("clinical_triage_rulesets").select("*").eq("ruleset_id", ruleset_id).limit(1).execute().data or []
        if not rows: return jsonify({"error": "Ruleset version not found"}), 404
        if not valid_approval(rows[0]): return jsonify({"error": "Complete genuine approval metadata is required"}), 409
        if not isinstance(rows[0].get("ruleset_payload"), dict) or not rows[0]["ruleset_payload"]: return jsonify({"error": "Ruleset payload is incomplete"}), 409
        result = client.rpc("activate_clinical_triage_ruleset", {"p_ruleset_id":ruleset_id,"p_actor_id":str(user.id)}).execute()
        return jsonify({"ruleset": result.data, "message":"Approved ruleset activated"}), 200
    except Exception as exc:
        print("TRIAGE RULESET ACTIVATION ERROR:", repr(exc))
        return jsonify({"error": "Unable to activate triage ruleset"}), 500

ALLOWED_ROLES = ["nurse", "doctor"]


def calculate_age(date_of_birth):
    """
    Calculate age accurately from a date of birth.

    Supports Python date objects, datetime objects and ISO date strings.
    Returns None if the date is missing, invalid or in the future.
    """

    if not date_of_birth:
        return None

    try:
        if isinstance(date_of_birth, datetime):
            dob = date_of_birth.date()

        elif isinstance(date_of_birth, date):
            dob = date_of_birth

        elif isinstance(date_of_birth, str):
            dob = date.fromisoformat(date_of_birth.strip())

        else:
            return None

        today = date.today()

        if dob > today:
            return None

        age = today.year - dob.year

        if (today.month, today.day) < (dob.month, dob.day):
            age -= 1

        return age

    except (ValueError, TypeError):
        return None


def valid_uuid(value):
    try:
        UUID(str(value))
        return True
    except (ValueError, TypeError):
        return False


def normalize_symptom(value):
    if not isinstance(value, str):
        return ""

    return re.sub(r"\s+", " ", value.strip().casefold())


def deduplicate_symptoms(symptoms):
    unique_symptoms = []
    symptom_indexes = {}

    for symptom in symptoms:
        if not isinstance(symptom, dict):
            continue

        name = symptom.get("symptom_name")
        normalized_name = normalize_symptom(name)

        if not normalized_name:
            continue

        if normalized_name not in symptom_indexes:
            symptom_indexes[normalized_name] = len(unique_symptoms)
            unique_symptoms.append(dict(symptom))

        else:
            existing = unique_symptoms[symptom_indexes[normalized_name]]

            for field in ["description", "duration", "severity"]:
                if not existing.get(field) and symptom.get(field):
                    existing[field] = symptom[field]

    return unique_symptoms


def get_user_client(user):
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, None

    token = auth_header.split(" ", 1)[1]
    client = get_authenticated_client(token)

    role_result = (
        client.table("user_roles")
        .select("role")
        .eq("user_id", user.id)
        .single()
        .execute()
    )

    return client, role_result.data["role"]


def _set_triage_stage(diagnostics, stage):
    if diagnostics is not None:
        diagnostics["stage"] = stage


def load_visit_assessment_records(client, patient_id, visit_id, assessment_id, diagnostics=None):
    """Load one visit and one assessment's observations without mixing reassessments."""
    _set_triage_stage(diagnostics, "patient_retrieval")
    patient_result = (
        client.table("patients")
        .select("id, date_of_birth, gender")
        .eq("id", patient_id)
        .single()
        .execute()
    )
    if not patient_result.data:
        raise ValueError("Patient not found")

    patient = dict(patient_result.data)
    patient["age"] = calculate_age(patient.get("date_of_birth"))

    _set_triage_stage(diagnostics, "visit_validation")
    visit_result = (
        client.table("visits")
        .select(
            "id, patient_id, pregnancy_status, pregnancy_evidence_source, "
            "pregnancy_assessed_at, pregnancy_assessed_by"
        )
        .eq("id", visit_id)
        .single()
        .execute()
    )
    if not visit_result.data:
        raise ValueError("Visit not found")

    visit = visit_result.data
    if visit.get("patient_id") != patient_id:
        raise ValueError("Visit does not belong to this patient")

    _set_triage_stage(diagnostics, "assessment_session_ownership_validation")
    if not find_assessment_session(client, assessment_id, visit_id, patient_id):
        raise ValueError("Assessment session does not belong to this patient and visit")

    # Member 2's visit-level context is normalized to Member 3's accepted values.
    patient["pregnancy_status"] = (
        visit.get("pregnancy_status") or "NOT_ASSESSED"
    )
    patient["pregnancy_evidence_source"] = (
        visit.get("pregnancy_evidence_source") or "UNKNOWN"
    )
    patient["pregnancy_assessed_at"] = visit.get("pregnancy_assessed_at")
    patient["pregnancy_assessed_by"] = visit.get("pregnancy_assessed_by")

    _set_triage_stage(diagnostics, "symptom_retrieval")
    symptoms_result = (
        client.table("patient_symptoms")
        .select("symptom_name, description, duration, severity")
        .eq("visit_id", visit_id)
        .eq("assessment_session_id", assessment_id)
        .execute()
    )
    symptoms = deduplicate_symptoms(symptoms_result.data or [])

    _set_triage_stage(diagnostics, "vital_sign_retrieval")
    vitals_result = (
        client.table("vital_signs")
        .select("*")
        .eq("visit_id", visit_id)
        .eq("assessment_session_id", assessment_id)
        .order("recorded_at", desc=True)
        .limit(1)
        .execute()
    )
    vital_records = vitals_result.data or []
    vital_signs = vital_records[0] if vital_records else {}

    _set_triage_stage(diagnostics, "observation_retrieval")
    observations_result = (
        client.table("clinical_observations")
        .select(
            "observation_id, visit_id, assessment_id, observation_code, "
            "observation_name, value_type, status, boolean_value, "
            "numeric_value, text_value, unit, notes, recorded_at, recorded_by"
        )
        .eq("visit_id", visit_id)
        .eq("assessment_id", assessment_id)
        .order("recorded_at", desc=True)
        .execute()
    )

    snapshot = build_current_observation_snapshot_from_database_rows(
        observations_result.data or [],
        visit_id,
        assessment_id,
    )
    if not snapshot["is_valid"]:
        raise ValueError(
            "Stored clinical observation history is invalid: "
            + "; ".join(snapshot.get("errors", []))
        )

    clinical_observations = list(snapshot["current_observations"])

    # Conflicting latest findings are explicitly represented as UNKNOWN,
    # never converted into YES or NO and never silently used as a finding.
    for conflict in snapshot.get("conflicting_observations", []):
        conflict_records = conflict.get("records", [])
        latest_record = conflict_records[0] if conflict_records else {}
        code = conflict.get("observation_code")
        if not code:
            continue
        clinical_observations.append({
            "observation_code": code,
            "observation_name": code,
            "value_type": latest_record.get("value_type", "TEXT"),
            "status": "UNKNOWN",
            "value": None,
            "unit": None,
            "notes": conflict.get("reason", "Conflicting latest observations require clinician review."),
            "recorded_at": latest_record.get("recorded_at"),
        })

    return patient, symptoms, vital_signs, clinical_observations, visit, snapshot


def evaluate_saved_visit(client, patient_id, visit_id, assessment_id, diagnostics=None):
    (
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
        visit,
        snapshot,
    ) = load_visit_assessment_records(
        client,
        patient_id,
        visit_id,
        assessment_id,
        diagnostics,
    )

    # Approved registry evaluation is an explicit adapter boundary. Until a
    # clinical criteria interpreter is reviewed, this returns unsupported and
    # never converts draft output into a final classification.
    _set_triage_stage(diagnostics, "approved_ruleset_lookup")
    try:
        ruleset = load_active_approved_ruleset()
    except Exception as error:
        logger.warning(
            "clinical_triage_ruleset_lookup_unavailable request_id=%s exception_type=%s exception_message=%s",
            (diagnostics or {}).get("request_id", "unavailable"),
            type(error).__name__, _safe_exception_message(error),
        )
        ruleset = None
    approved_adapter = evaluate_with_approved_ruleset(
        ruleset, patient, symptoms, vital_signs, clinical_observations
    )
    _set_triage_stage(diagnostics, "triage_engine_evaluation")
    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
    )
    result["clinical_observation_history"] = {
        "visit_id": visit_id,
        "assessment_id": assessment_id,
        "history_record_count": snapshot.get("history_record_count", 0),
        "current_observation_count": snapshot.get("current_observation_count", 0),
        "conflicting_observations": snapshot.get("conflicting_observations", []),
    }
    result["approved_ruleset_evaluation"] = approved_adapter
    result["assessment_inputs"] = {
        "patient": patient,
        "symptoms": symptoms,
        "vital_signs": vital_signs,
        "clinical_observations": clinical_observations,
    }
    return result


def persist_triage_result_trace(client, patient_id, visit_id, assessment_id, result, diagnostics=None):
    """Append an audit trace without altering triage_assessments."""
    if diagnostics is not None:
        diagnostics["stage"] = "assessment_session_ownership_validation"
    sessions = (client.table("assessment_sessions")
        .select("id, patient_id, visit_id, created_at, updated_at")
        .eq("id", assessment_id).eq("patient_id", patient_id)
        .eq("visit_id", visit_id).limit(1).execute().data or [])
    if len(sessions) != 1:
        raise ValueError("Assessment session does not match patient and visit")
    adapter = result.get("approved_ruleset_evaluation") or {}
    provisional = result.get("provisional_triage") or {}
    is_final = bool(
        CLASSIFICATION_ENABLED
        and adapter.get("evaluation_status") == "completed"
        and adapter.get("classification_status") == "APPROVED"
        and adapter.get("urgency_level")
        and valid_approval(adapter)
    )
    record = {
        "patient_id": patient_id, "visit_id": visit_id,
        "assessment_session_id": assessment_id,
        "assessment_at": sessions[0].get("updated_at") or sessions[0].get("created_at"),
        "ruleset_id": adapter.get("ruleset_id"),
        "protocol_name": adapter.get("protocol_name") or provisional.get("protocol_name"),
        "protocol_version": adapter.get("protocol_version") or provisional.get("protocol_version"),
        "approval_reference": adapter.get("approval_reference"),
        "evaluator_status": result.get("evaluation_status", "unknown"),
        "classification_status": (
            "APPROVED" if is_final else
            "PROVISIONAL" if provisional.get("classification_status") == "PROVISIONAL"
            else "PENDING_CLINICAL_APPROVAL"
        ),
        "evaluator_result": result,
    }
    # Trace writes are intentionally service-role-only in the migration.
    # Keep assessment-session ownership validation on the authenticated client,
    # then perform the append-only insert with the backend admin client.
    if diagnostics is not None:
        diagnostics["stage"] = "service_role_client_initialization"
    trace_client = get_admin_client()
    if diagnostics is not None:
        diagnostics["service_role_client_initialized"] = True
        diagnostics["stage"] = "trace_insert"
    trace_client.table("clinical_triage_result_traces").insert(record).execute()
    if diagnostics is not None:
        diagnostics["trace_insert_succeeded"] = True


# 1. Evaluate manually supplied assessment inputs
@triage_bp.route("/api/triage/evaluate", methods=["POST"])
def evaluate_triage():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        clinical_observations = data.get("clinical_observations")

        result = run_triage_engine(
            data.get("patient"),
            data.get("symptoms"),
            data.get("vital_signs"),
            clinical_observations
        )

        return jsonify({
            "message": "Triage assessment processed",
            "triage_result": result
        }), 200

    except Exception as error:
        print("TRIAGE EVALUATION ERROR:", repr(error))
        return jsonify({"error": "Unable to evaluate triage assessment"}), 500


# 2. Evaluate assessment using existing Supabase records
@triage_bp.route("/api/triage/evaluate-from-records", methods=["POST"])
def evaluate_from_records():
    request_id = str(uuid4())
    diagnostics = {
        "request_id": request_id,
        "stage": "authentication",
        "service_role_client_initialized": False,
        "trace_insert_succeeded": False,
    }
    try:
        user, error = verify_user()
    except Exception as auth_error:
        _triage_diagnostic(request_id, diagnostics["stage"], auth_error, 500)
        return jsonify({
            "error": "Unable to authenticate the triage request.",
            "request_id": request_id,
        }), 500

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    patient_id = data.get("patient_id")
    visit_id = data.get("visit_id")
    assessment_id = data.get("assessment_id")

    if not patient_id or not visit_id or not assessment_id:
        return jsonify({
            "error": "Patient ID, visit ID and assessment ID are required"
        }), 400

    if (
        not valid_uuid(patient_id)
        or not valid_uuid(visit_id)
        or not valid_uuid(assessment_id)
    ):
        return jsonify({"error": "Invalid patient, visit or assessment ID"}), 400

    try:
        diagnostics["stage"] = "authenticated_client_and_role_check"
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        diagnostics["stage"] = "saved_record_evaluation"
        result = evaluate_saved_visit(client, patient_id, visit_id, assessment_id, diagnostics)
        persist_triage_result_trace(
            client, patient_id, visit_id, assessment_id, result, diagnostics
        )

        return jsonify({
            "message": "Patient assessment records processed successfully",
            "patient_id": patient_id,
            "visit_id": visit_id,
            "request_id": request_id,
            "trace_persisted": diagnostics["trace_insert_succeeded"],
            "triage_result": result
        }), 200

    except ValueError as error:
        _triage_diagnostic(request_id, diagnostics["stage"], error, 400, diagnostics["service_role_client_initialized"], diagnostics["trace_insert_succeeded"])
        return jsonify({
            "error": str(error),
            "request_id": request_id,
            "stage": diagnostics["stage"],
            "trace_persisted": diagnostics["trace_insert_succeeded"],
        }), 400

    except Exception as error:
        _triage_diagnostic(request_id, diagnostics["stage"], error, 500, diagnostics["service_role_client_initialized"], diagnostics["trace_insert_succeeded"])
        return jsonify({
            "error": "Unable to evaluate patient records. Check the backend diagnostic for this request.",
            "request_id": request_id,
            "stage": diagnostics["stage"],
            "trace_persisted": diagnostics["trace_insert_succeeded"],
        }), 500


# 3. Save only a completed, validated engine assessment
@triage_bp.route("/api/triage/assessments", methods=["POST"])
def save_triage_assessment():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    patient_id = data.get("patient_id")
    visit_id = data.get("visit_id")
    assessment_id = data.get("assessment_id")

    if not patient_id or not visit_id or not assessment_id:
        return jsonify({
            "error": "Patient ID, visit ID and assessment ID are required"
        }), 400

    if (
        not valid_uuid(patient_id)
        or not valid_uuid(visit_id)
        or not valid_uuid(assessment_id)
    ):
        return jsonify({"error": "Invalid patient, visit or assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        engine_result = evaluate_saved_visit(
            client,
            patient_id,
            visit_id,
            assessment_id,
        )

        if not CLASSIFICATION_ENABLED:
            return jsonify({
                "error": "Final clinical classification is disabled pending approved protocol and release evidence.",
                "evaluation_status": engine_result.get("evaluation_status"),
                "classification_status": "PENDING_CLINICAL_APPROVAL",
                "urgency_level": None,
                "triage_result": prepare_triage_result_for_display(engine_result),
            }), 409

        if engine_result.get("evaluation_status") != "completed":
            return jsonify({
                "error": "Clinical evaluation is not completed. Assessment was not saved.",
                "evaluation_status": engine_result.get("evaluation_status"),
                "urgency_level": None,
                "triage_result": engine_result
            }), 409

        validation = validate_engine_output(engine_result)

        if not validation["is_valid"]:
            return jsonify({
                "error": "Engine output failed validation.",
                "validation_error": validation["error"]
            }), 422

        assessment_data = {
            # Reuse the assessment-session UUID that scopes its observations.
            "id": assessment_id,
            "patient_id": patient_id,
            "visit_id": visit_id,
            "urgency_level": engine_result["urgency_level"],
            "possible_conditions": engine_result["possible_conditions"],
            "red_flags": engine_result["red_flags"],
            "explanation": engine_result["explanation"],
            "missing_information": engine_result["missing_information"],
            "created_by": user.id
        }

        result = (
            client.table("triage_assessments")
            .insert(assessment_data)
            .execute()
        )

        return jsonify({
            "message": "Validated triage assessment saved successfully",
            "assessment": result.data
        }), 201

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception as error:
        print("TRIAGE SAVE ERROR:", repr(error))
        return jsonify({"error": "Unable to save triage assessment"}), 500


# 4. Retrieve one assessment
@triage_bp.route("/api/triage/assessments/<assessment_id>", methods=["GET"])
def get_triage_assessment(assessment_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(assessment_id):
        return jsonify({"error": "Invalid assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        rows = (
            client.table("triage_assessments")
            .select("*")
            .eq("id", assessment_id)
            .limit(1)
            .execute()
            .data
            or []
        )

        if not rows:
            return jsonify({
                "error": "No saved clinical triage assessment exists for this assessment session.",
                "assessment_status": "NOT_SAVED"
            }), 404

        return jsonify({
            "assessment": prepare_triage_result_for_display(rows[0])
        }), 200
    except Exception as error:
        print("TRIAGE RETRIEVE ERROR:", repr(error))
        return jsonify({"error": "Unable to retrieve triage assessment"}), 500
# 5. Submit or revise doctor feedback through the atomic database function
@triage_bp.route(
    "/api/triage/assessments/<assessment_id>/feedback",
    methods=["POST"]
)
def submit_doctor_feedback(assessment_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(assessment_id):
        return jsonify({"error": "Invalid assessment ID"}), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    feedback = data.get("doctor_feedback")
    corrected_urgency = data.get("corrected_urgency")
    correction_reason = data.get("correction_reason")

    if feedback not in ["agree", "disagree"]:
        return jsonify({
            "error": "Feedback must be agree or disagree"
        }), 400

    if feedback == "disagree":
        if corrected_urgency not in ["Emergency", "Urgent", "Routine"]:
            return jsonify({
                "error": "Valid corrected urgency required"
            }), 400

        if not isinstance(correction_reason, str) or not correction_reason.strip():
            return jsonify({
                "error": "Correction reason required"
            }), 400
    else:
        corrected_urgency = None
        correction_reason = None

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role != "doctor":
            return jsonify({
                "error": "Only doctors can submit feedback"
            }), 403

        result = client.rpc(
            "submit_doctor_feedback",
            {
                "target_assessment_id": assessment_id,
                "feedback_value": feedback,
                "corrected_urgency_value": corrected_urgency,
                "correction_reason_value": correction_reason.strip()
                if isinstance(correction_reason, str)
                else None
            }
        ).execute()

        response_data = result.data

        if isinstance(response_data, str):
            import json
            response_data = json.loads(response_data)

        return jsonify(response_data), 200

    except Exception as error:
        error_message = str(error)
        print("DOCTOR FEEDBACK ERROR:", repr(error))

        if "Assessment not found" in error_message:
            return jsonify({"error": "Assessment not found"}), 404

        if "Only doctors" in error_message:
            return jsonify({"error": "Only doctors can submit feedback"}), 403

        if "Authentication required" in error_message:
            return jsonify({"error": "Authentication required"}), 401

        return jsonify({
            "error": "Unable to save doctor feedback"
        }), 500


# 6. Retrieve patient assessment history
@triage_bp.route(
    "/api/triage/patients/<patient_id>/history",
    methods=["GET"]
)
def get_patient_assessment_history(patient_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(patient_id):
        return jsonify({"error": "Invalid patient ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        result = (
            client.table("triage_assessments")
            .select(
                "id, visit_id, urgency_level, possible_conditions, "
                "red_flags, explanation, missing_information, "
                "doctor_feedback, corrected_urgency, "
                "correction_reason, reviewed_by, reviewed_at, created_at"
            )
            .eq("patient_id", patient_id)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify({
            "patient_id": patient_id,
            "assessment_history": [
                prepare_triage_result_for_display(row)
                for row in (result.data or [])
            ]
        }), 200

    except Exception as error:
        print("ASSESSMENT HISTORY ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve assessment history"
        }), 500


# Nurse history list used by the assessment-history and triage-results pages.
@triage_bp.route("/api/nurse/assessment-history", methods=["GET"])
def get_nurse_assessment_history():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role != "nurse":
            return jsonify({"error": "Nurse access required"}), 403

        assessments = (
            client.table("triage_assessments")
            .select(
                "id, patient_id, visit_id, urgency_level, possible_conditions, "
                "red_flags, explanation, missing_information, created_at"
            )
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )

        patient_ids = list({
            row.get("patient_id")
            for row in assessments
            if row.get("patient_id")
        })
        patients_by_id = {}

        if patient_ids:
            patient_rows = (
                client.table("patients")
                .select("id, first_name, last_name, patient_code")
                .in_("id", patient_ids)
                .execute()
                .data
                or []
            )
            patients_by_id = {
                row["id"]: row
                for row in patient_rows
                if row.get("id")
            }

        history = []
        for row in assessments:
            item = dict(row)
            item["patient"] = patients_by_id.get(item.get("patient_id"))
            history.append(prepare_triage_result_for_display(item))

        return jsonify({"assessment_history": history}), 200

    except Exception as error:
        print("NURSE ASSESSMENT HISTORY ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve assessment history"
        }), 500


# 7. Retrieve all feedback revisions for one assessment
@triage_bp.route(
    "/api/triage/assessments/<assessment_id>/feedback-history",
    methods=["GET"]
)
def get_doctor_feedback_history(assessment_id):
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    if not valid_uuid(assessment_id):
        return jsonify({"error": "Invalid assessment ID"}), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication token is required"}), 401

        if role != "doctor":
            return jsonify({
                "error": "Only doctors can access feedback history"
            }), 403

        authorized_assignments = (
            get_admin_client()
            .table("doctor_assignments")
            .select("id")
            .eq("assessment_id", assessment_id)
            .eq("doctor_user_id", str(user.id))
            .in_("assignment_status", ["ACCEPTED", "COMPLETED"])
            .limit(1)
            .execute()
            .data
            or []
        )
        if not authorized_assignments:
            return jsonify({"error": "Assessment not found for this doctor"}), 404

        result = (
            client.table("doctor_feedback_history")
            .select(
                "id, assessment_id, doctor_id, doctor_feedback, "
                "corrected_urgency, correction_reason, reviewed_at"
            )
            .eq("assessment_id", assessment_id)
            .eq("doctor_id", str(user.id))
            .order("reviewed_at", desc=True)
            .execute()
        )

        return jsonify({
            "assessment_id": assessment_id,
            "feedback_history": result.data or []
        }), 200

    except Exception as error:
        print("FEEDBACK HISTORY ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve feedback history"
        }), 500


@triage_bp.route("/api/triage/assessment-sessions/latest", methods=["GET"])
def resume_latest_assessment_session():
    """Resume the appropriate open assessment session for this visit."""
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    patient_id = request.args.get("patient_id")
    visit_id = request.args.get("visit_id")
    if not valid_uuid(patient_id) or not valid_uuid(visit_id):
        return jsonify({"error": "Valid patient_id and visit_id are required"}), 400

    try:
        client, role = get_user_client(user)
        if not client:
            return jsonify({"error": "Authentication required"}), 401
        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        visit_rows = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .limit(1)
            .execute()
            .data or []
        )
        if not visit_rows:
            return jsonify({"error": "Visit not found"}), 404
        if str(visit_rows[0].get("patient_id")) != str(patient_id):
            return jsonify({"error": "Visit does not belong to this patient"}), 403

        session_rows = (
            client.table("assessment_sessions")
            .select("id, patient_id, visit_id, created_by, session_status, created_at, updated_at")
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .eq("session_status", "OPEN")
            .order("created_at", desc=True)
            .execute()
            .data or []
        )
        if not session_rows:
            return jsonify({"assessment_session": None, "observations": []}), 200

        # Visits can be continued by another nurse. Prefer the newest open
        # session that already owns saved symptoms so prediction resumes the
        # same session instead of silently creating an empty parallel one.
        symptom_rows = (
            client.table("patient_symptoms")
            .select("assessment_session_id")
            .eq("visit_id", visit_id)
            .execute()
            .data or []
        )
        symptom_session_ids = {
            str(row.get("assessment_session_id"))
            for row in symptom_rows
            if row.get("assessment_session_id")
        }
        session = next(
            (row for row in session_rows if str(row.get("id")) in symptom_session_ids),
            session_rows[0],
        )
        observations = (
            client.table("clinical_observations")
            .select(
                "observation_id, visit_id, assessment_id, observation_code, "
                "observation_name, value_type, status, boolean_value, "
                "numeric_value, text_value, unit, notes, recorded_at, recorded_by"
            )
            .eq("visit_id", visit_id)
            .eq("assessment_id", session["id"])
            .order("recorded_at", desc=True)
            .execute()
            .data or []
        )
        return jsonify({"assessment_session": session, "observations": observations}), 200
    except Exception as exc:
        print("RESUME ASSESSMENT SESSION ERROR:", type(exc).__name__, getattr(exc, "code", ""))
        return jsonify({"error": "Unable to resume the open assessment session"}), 500


@triage_bp.route("/api/triage/assessment-sessions", methods=["POST"])
def create_assessment_session():
    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True) or {}

    patient_id = data.get("patient_id")
    visit_id = data.get("visit_id")
    session_id = data.get("assessment_session_id")

    if not all([
        valid_uuid(patient_id),
        valid_uuid(visit_id),
        valid_uuid(session_id),
    ]):
        return jsonify({
            "error": "Valid patient, visit and assessment session IDs are required"
        }), 400

    try:
        client, role = get_user_client(user)

        if not client:
            return jsonify({"error": "Authentication required"}), 401

        if role not in ALLOWED_ROLES:
            return jsonify({"error": "Clinical staff access required"}), 403

        visit_rows = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .limit(1)
            .execute()
            .data or []
        )

        if not visit_rows:
            return jsonify({"error": "Visit not found"}), 404

        if str(visit_rows[0]["patient_id"]) != str(patient_id):
            return jsonify({
                "error": "Visit does not belong to this patient"
            }), 400

        existing = (
            client.table("assessment_sessions")
            .select("*")
            .eq("id", session_id)
            .limit(1)
            .execute()
            .data or []
        )

        if existing:
            session = existing[0]

            if (
                str(session["patient_id"]) != str(patient_id)
                or str(session["visit_id"]) != str(visit_id)
            ):
                return jsonify({
                    "error": "Assessment session belongs to another patient or visit"
                }), 409

            return jsonify({
                "message": "Assessment session already exists",
                "assessment_session": session
            }), 200

        saved = (
            client.table("assessment_sessions")
            .insert({
                "id": session_id,
                "patient_id": patient_id,
                "visit_id": visit_id,
                "created_by": str(user.id),
                "session_status": "OPEN",
            })
            .execute()
        )

        return jsonify({
            "message": "Assessment session created",
            "assessment_session": saved.data[0]
        }), 201

    except Exception as exc:
        print("CREATE ASSESSMENT SESSION ERROR:", repr(exc))
        error_text = str(exc).lower()
        if "assessment_sessions" in error_text and any(
            marker in error_text
            for marker in ("does not exist", "schema cache", "could not find the table")
        ):
            return jsonify({
                "error": "The assessment-session database setup is missing. In Supabase SQL Editor, apply or rerun src/backend/migrations/20261218_create_assessment_sessions.sql, then restart the backend and retry."
            }), 503
        if any(marker in error_text for marker in ("permission denied", "row-level security", "violates row-level security")):
            return jsonify({
                "error": "Supabase denied access to the assessment session. Apply the session table grants and policies from 20261218_create_assessment_sessions.sql, and confirm this signed-in user has the nurse role in user_roles."
            }), 403
        if "foreign key" in error_text:
            return jsonify({
                "error": "The patient, visit, or staff account is missing from Supabase. Confirm the selected visit belongs to this patient and the staff account exists in Supabase Auth."
            }), 400
        if "duplicate key" in error_text:
            return jsonify({
                "error": "This assessment session ID already exists with different data. Refresh the page and start a new assessment session."
            }), 409
        return jsonify({
            "error": "Unable to create assessment session. Check the backend log for CREATE ASSESSMENT SESSION ERROR and confirm the Supabase migration is applied."
        }), 500
