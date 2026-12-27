
from flask import Blueprint, jsonify
from uuid import UUID

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.triage_result_visibility_service import (
    prepare_triage_result_for_display,
)


doctor_clinical_review_bp = Blueprint("doctor_clinical_review", __name__)


def _valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _doctor_context():
    user, error = verify_user()

    if error:
        return None, None, (
            jsonify({"error": error}),
            401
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

        role = (role_result.data or {}).get("role")

        if role != "doctor":
            return None, None, (
                jsonify({"error": "Only doctors can access this clinical review"}),
                403
            )

        profile_result = (
            client.table("staff_profiles")
            .select("approval_status, role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        profile = profile_result.data or {}

        if (
            profile.get("approval_status") != "approved"
            or profile.get("role") != "doctor"
        ):
            return None, None, (
                jsonify({"error": "An approved doctor profile is required"}),
                403
            )

        return user, client, None

    except Exception as exc:
        print("DOCTOR CLINICAL AUTH ERROR:", repr(exc))

        return None, None, (
            jsonify({"error": "Unable to verify doctor permissions"}),
            500
        )


def _saved_triage_trace_for_session(client, patient_id, visit_id, assessment_session_id):
    """Return the saved evaluator summary for one exact assessment session."""
    trace_rows = (
        client.table("clinical_triage_result_traces")
        .select(
            "trace_id, patient_id, visit_id, assessment_session_id, "
            "evaluator_status, classification_status, evaluator_result, "
            "assessment_at, evaluated_at"
        )
        .eq("patient_id", patient_id)
        .eq("visit_id", visit_id)
        .eq("assessment_session_id", assessment_session_id)
        .order("evaluated_at", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not trace_rows:
        return None

    trace = trace_rows[0]
    evaluator_result = trace.get("evaluator_result")
    evaluator_result = evaluator_result if isinstance(evaluator_result, dict) else {}
    provisional = evaluator_result.get("provisional_triage")
    provisional = provisional if isinstance(provisional, dict) else {}
    approved_result = evaluator_result.get("approved_ruleset_evaluation")
    approved_result = approved_result if isinstance(approved_result, dict) else {}
    trace_classification_status = str(trace.get("classification_status") or "").upper()
    is_approved_trace = trace_classification_status == "APPROVED"
    explanation = evaluator_result.get("explanation")
    if isinstance(explanation, dict):
        explanation = explanation.get("summary") or explanation.get("reason")
    if is_approved_trace:
        category = approved_result.get("category") or evaluator_result.get("category")
        reason = approved_result.get("reason") or explanation
        important_findings = (
            approved_result.get("supporting_observations")
            or evaluator_result.get("supporting_observations")
            or []
        )
    else:
        category = (
            provisional.get("category")
            or approved_result.get("category")
            or evaluator_result.get("category")
        )
        reason = provisional.get("reason") or approved_result.get("reason") or explanation
        important_findings = provisional.get("supporting_observations") or []

    if isinstance(important_findings, list):
        important_findings = [
            item if isinstance(item, str) else {
                key: item[key]
                for key in ("observation_name", "observation_code", "rule_id", "status")
                if isinstance(item, dict) and item.get(key) is not None
            }
            for item in important_findings
            if isinstance(item, str) or isinstance(item, dict)
        ]
    else:
        important_findings = []

    return {
        "trace_id": trace.get("trace_id"),
        "patient_id": trace.get("patient_id"),
        "visit_id": trace.get("visit_id"),
        "assessment_session_id": trace.get("assessment_session_id"),
        "category": category,
        "classification_status": (
            trace.get("classification_status")
            or approved_result.get("classification_status")
            or provisional.get("classification_status")
        ),
        "clinical_approval_status": (
            None if is_approved_trace else provisional.get("clinical_approval_status")
        ),
        "evaluator_status": trace.get("evaluator_status"),
        "reason": reason,
        "important_findings": important_findings,
        "assessment_at": trace.get("evaluated_at") or trace.get("assessment_at"),
    }


def _attach_patient_clinical_information(client, patient):
    """Add optional patient-level fields without breaking older schemas during migration rollout."""
    patient_id = patient.get("id")
    if not patient_id:
        return patient
    try:
        rows = (
            client.table("patients")
            .select("id, blood_group, height_cm, weight_kg")
            .eq("id", patient_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if rows:
            patient.update({
                "blood_group": rows[0].get("blood_group"),
                "height_cm": rows[0].get("height_cm"),
                "weight_kg": rows[0].get("weight_kg"),
            })
    except Exception:
        # Keep existing patient and visit workflows available until the additive
        # patient-information migration has been applied in each environment.
        patient.update({"blood_group": None, "height_cm": None, "weight_kg": None})
    return patient


@doctor_clinical_review_bp.get(
    "/api/doctor/assignments/<assignment_id>/referral-summary"
)
def get_pending_referral_summary(assignment_id):
    """Expose a limited read-only summary to the doctor assigned to a pending referral."""
    # The authenticated Supabase client cannot read these tables under current
    # RLS. Use the server-held admin client only after _doctor_context verifies
    # an approved doctor and the query below binds every read to that doctor's
    # REQUESTED assignment, its patient, visit, and explicit assessment session.
    # No client-supplied patient/visit/session identifiers or broad record fields
    # are accepted, and no RLS policy is changed.
    user, client, failure = _doctor_context()
    if failure:
        return failure

    assignment_id = _valid_uuid(assignment_id)
    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    try:
        assignment_result = (
            client.table("doctor_assignments")
            .select("id, patient_id, visit_id, assessment_session_id, assignment_status")
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        assignment = assignment_result.data
        if not assignment:
            return jsonify({"error": "Referral not found or not assigned to this doctor"}), 404
        if assignment.get("assignment_status") != "REQUESTED":
            return jsonify({"error": "This summary is only available for a pending referral"}), 409

        patient_id = assignment.get("patient_id")
        visit_id = assignment.get("visit_id")
        session_id = assignment.get("assessment_session_id")
        patient_result = (
            client.table("patients")
            .select("id, patient_code, first_name, last_name")
            .eq("id", patient_id)
            .maybe_single()
            .execute()
        )
        patient = patient_result.data
        if not patient:
            return jsonify({"error": "Referral patient was not found"}), 404
        patient = _attach_patient_clinical_information(client, patient)

        visit_result = (
            client.table("visits")
            .select("id, patient_id, created_at")
            .eq("id", visit_id)
            .eq("patient_id", patient_id)
            .maybe_single()
            .execute()
        )
        visit = visit_result.data
        if not visit:
            return jsonify({"error": "Referral visit does not belong to this patient"}), 409

        symptoms = []
        vital_signs = None
        triage_result = None
        triage_result_status = "NOT_SAVED"
        session_status = "NOT_LINKED"
        if session_id:
            session_result = (
                client.table("assessment_sessions")
                .select("id, patient_id, visit_id")
                .eq("id", session_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                .limit(1)
                .execute()
            )
            if not (session_result.data or []):
                return jsonify({"error": "Referral assessment session does not match its patient and visit"}), 409
            session_status = "AVAILABLE"
            symptoms = (
                client.table("patient_symptoms")
                .select("symptom_name, severity, duration, onset_date")
                .eq("visit_id", visit_id)
                .eq("assessment_session_id", session_id)
                .execute()
                .data
                or []
            )
            vital_rows = (
                client.table("vital_signs")
                .select(
                    "temperature, heart_rate, systolic_bp, diastolic_bp, "
                    "respiratory_rate, oxygen_saturation, avpu, recorded_at"
                )
                .eq("visit_id", visit_id)
                .eq("assessment_session_id", session_id)
                .order("recorded_at", desc=True)
                .limit(1)
                .execute()
                .data
                or []
            )
            vital_signs = vital_rows[0] if vital_rows else None
            try:
                triage_result = _saved_triage_trace_for_session(
                    client, patient_id, visit_id, session_id
                )
                if triage_result:
                    triage_result_status = "AVAILABLE"
            except Exception:
                triage_result_status = "UNAVAILABLE"

        return jsonify({
            "assignment_id": assignment_id,
            "patient": patient,
            "visit": {"id": visit.get("id"), "created_at": visit.get("created_at")},
            "assessment_session_id": session_id,
            "assessment_session_status": session_status,
            "symptoms": symptoms,
            "vital_signs": vital_signs,
            "triage_result_trace": triage_result,
            "triage_result_status": triage_result_status,
        }), 200
    except Exception:
        print("DOCTOR PENDING REFERRAL SUMMARY UNAVAILABLE")
        return jsonify({"error": "Unable to load the referral clinical summary"}), 500

@doctor_clinical_review_bp.get(
    "/api/doctor/assignments/<assignment_id>/clinical-record"
)
def get_assigned_clinical_record(assignment_id):

    user, client, failure = _doctor_context()

    if failure:
        return failure

    assignment_id = _valid_uuid(assignment_id)

    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    try:
        # Only the doctor assigned to this referral can access it.
        assignment_result = (
            client.table("doctor_assignments")
            .select("*")
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .maybe_single()
            .execute()
        )

        assignment = assignment_result.data

        if not assignment:
            return jsonify({
                "error": "Assignment not found or not assigned to this doctor"
            }), 404

        if assignment.get("assignment_status") not in {
            "ACCEPTED",
            "COMPLETED"
        }:
            return jsonify({
                "error": "Accept the assignment before accessing this clinical record",
                "assignment_status": assignment.get("assignment_status")
            }), 409

        patient_id = assignment.get("patient_id")
        visit_id = assignment.get("visit_id")
        assessment_id = assignment.get("assessment_id")
        assessment_session_id = assignment.get("assessment_session_id")
        prediction = None
        prediction_status = "NOT_LINKED"

        prediction_id = assignment.get("prediction_result_id")
        if prediction_id:
            prediction_result = (
                client.table("disease_prediction_demo_results")
                .select(
                    "id, patient_id, visit_id, model_version, feature_schema_version, "
                    "prediction_output, input_features, input_snapshot, "
                    "input_snapshot_version, mode, score_type, created_at"
                )
                .eq("id", str(prediction_id))
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
            )
            if assessment_session_id:
                prediction_result = prediction_result.eq(
                    "assessment_session_id", assessment_session_id
                )
            prediction_result = prediction_result.limit(1).execute()
            prediction_rows = prediction_result.data
            prediction = prediction_rows[0] if prediction_rows else None
            prediction_status = "AVAILABLE" if prediction else "LINKED_RECORD_MISSING"

        # Patient information
        patient_result = (
            client.table("patients")
            .select(
                "id, patient_code, first_name, last_name, "
                "date_of_birth, gender, phone, email, address, created_by"
            )
            .eq("id", patient_id)
            .maybe_single()
            .execute()
        )

        patient = patient_result.data

        if not patient:
            return jsonify({"error": "Assigned patient was not found"}), 404
        patient = _attach_patient_clinical_information(client, patient)

        # Verify the visit belongs to the assigned patient.
        visit_result = (
            client.table("visits")
            .select("id, patient_id, chief_complaint, visit_type, pregnancy_status, pregnancy_evidence_source, created_at")
            .eq("id", visit_id)
            .eq("patient_id", patient_id)
            .maybe_single()
            .execute()
        )

        visit = visit_result.data

        if not visit:
            return jsonify({
                "error": "The assigned visit does not belong to this patient"
            }), 409

        # Session-scoped records are only loaded when the assignment carries
        # an explicit session link. Legacy assignments with no session remain
        # readable, but visit-level rows are never guessed into that session.
        assessment_session = None
        symptoms = []
        vital_records = []
        if assessment_session_id:
            session_result = (
                client.table("assessment_sessions")
                .select("id, patient_id, visit_id")
                .eq("id", assessment_session_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                .limit(1)
                .execute()
            )
            session_rows = session_result.data or []
            assessment_session = session_rows[0] if session_rows else None
            if not assessment_session:
                return jsonify({
                    "error": "The assignment assessment session does not match the assigned patient and visit"
                }), 409

            symptoms_result = (
                client.table("patient_symptoms")
                .select("symptom_name, description, duration, severity, onset_date")
                .eq("visit_id", visit_id)
                .eq("assessment_session_id", assessment_session_id)
                .execute()
            )
            symptoms = symptoms_result.data or []

            # Select the latest vital only inside the assigned session.
            vitals_result = (
                client.table("vital_signs")
                .select("*")
                .eq("visit_id", visit_id)
                .eq("assessment_session_id", assessment_session_id)
                .order("recorded_at", desc=True)
                .limit(1)
                .execute()
            )
            vital_records = vitals_result.data or []

        vital_signs = (
            vital_records[0]
            if vital_records
            else None
        )

        # Clinical observations use the assessment-session ID. The separate
        # assessment_id refers to a saved triage result when one exists.
        observations = []

        observation_session_id = assessment_session_id or assessment_id
        if observation_session_id:
            observation_result = (
                client.table("clinical_observations")
                .select(
                    "observation_id, visit_id, assessment_id, "
                    "observation_code, observation_name, value_type, "
                    "status, boolean_value, numeric_value, text_value, "
                    "unit, notes, recorded_at, recorded_by"
                )
                .eq("visit_id", visit_id)
                .eq("assessment_id", observation_session_id)
                .order("recorded_at", desc=True)
                .execute()
            )

            observations = observation_result.data or []

        # A saved AI assessment is optional because the current
        # evaluator can remain in draft/shadow mode.
        triage_assessment = None
        triage_result_trace = None
        triage_result_status = "NOT_SAVED"
        optional_warnings = []

        if assessment_id:
            saved_assessment_result = (
                client.table("triage_assessments")
                .select("*")
                .eq("id", assessment_id)
                .eq("patient_id", patient_id)
                .eq("visit_id", visit_id)
                # The Supabase client's maybe_single() can return None (rather
                # than an empty response with data=None) when no row matches.
                # This record is optional, so use a list response and unwrap it.
                .limit(1)
                .execute()
            )

            saved_assessments = saved_assessment_result.data
            triage_assessment = saved_assessments[0] if saved_assessments else None
            triage_assessment = prepare_triage_result_for_display(
                triage_assessment
            )
            if triage_assessment is not None:
                triage_result_status = "AVAILABLE"

        # Provisional and approved evaluator results are persisted separately
        # from legacy triage_assessments. Read only the latest trace attached
        # to this exact patient, visit, and assigned assessment session.
        if assessment_session_id:
            try:
                trace_rows = (
                    client.table("clinical_triage_result_traces")
                    .select(
                        "trace_id, patient_id, visit_id, assessment_session_id, "
                        "evaluator_status, classification_status, evaluator_result, "
                        "assessment_at, evaluated_at"
                    )
                    .eq("patient_id", patient_id)
                    .eq("visit_id", visit_id)
                    .eq("assessment_session_id", assessment_session_id)
                    .order("evaluated_at", desc=True)
                    .limit(1)
                    .execute()
                    .data
                    or []
                )
                if trace_rows:
                    trace = trace_rows[0]
                    evaluator_result = trace.get("evaluator_result")
                    evaluator_result = evaluator_result if isinstance(evaluator_result, dict) else {}
                    provisional = evaluator_result.get("provisional_triage")
                    provisional = provisional if isinstance(provisional, dict) else {}
                    approved_result = evaluator_result.get("approved_ruleset_evaluation")
                    approved_result = approved_result if isinstance(approved_result, dict) else {}
                    trace_classification_status = str(
                        trace.get("classification_status") or ""
                    ).upper()
                    is_approved_trace = trace_classification_status == "APPROVED"
                    explanation = evaluator_result.get("explanation")
                    if isinstance(explanation, dict):
                        explanation = explanation.get("summary") or explanation.get("reason")
                    if is_approved_trace:
                        category = approved_result.get("category") or evaluator_result.get("category")
                        reason = approved_result.get("reason") or explanation
                        important_findings = (
                            approved_result.get("supporting_observations")
                            or evaluator_result.get("supporting_observations")
                            or []
                        )
                    else:
                        category = (
                            provisional.get("category")
                            or approved_result.get("category")
                            or evaluator_result.get("category")
                        )
                        reason = provisional.get("reason") or approved_result.get("reason") or explanation
                        important_findings = provisional.get("supporting_observations") or []

                    triage_result_trace = {
                        "trace_id": trace.get("trace_id"),
                        "patient_id": trace.get("patient_id"),
                        "visit_id": trace.get("visit_id"),
                        "assessment_session_id": trace.get("assessment_session_id"),
                        "category": category,
                        "classification_status": (
                            trace.get("classification_status")
                            or approved_result.get("classification_status")
                            or provisional.get("classification_status")
                        ),
                        "clinical_approval_status": (
                            None if is_approved_trace
                            else provisional.get("clinical_approval_status")
                        ),
                        "evaluator_status": trace.get("evaluator_status"),
                        "reason": reason,
                        "important_findings": important_findings,
                        "assessment_at": trace.get("evaluated_at") or trace.get("assessment_at"),
                    }
                    triage_result_status = "AVAILABLE"
            except Exception as trace_error:
                triage_result_status = "UNAVAILABLE"
                print("DOCTOR TRIAGE RESULT TRACE UNAVAILABLE:", repr(trace_error))
                optional_warnings.append(
                    "The saved clinical triage result could not be loaded. Other patient and visit information remains available."
                )

        # Patient medical history is scoped to the assigned patient only.
        # These columns are used by the existing clinical_records.py API.
        medical_history_result = (
            client.table("medical_history")
            .select(
                "id, patient_id, condition_name, description, "
                "diagnosed_date, status, recorded_by, created_at"
            )
            .eq("patient_id", patient_id)
            .order("created_at", desc=True)
            .execute()
        )
        medical_history = medical_history_result.data or []

        # Feedback history is read from the existing triage urgency table.
        feedback_history = []
        feedback_history_status = "NOT_APPLICABLE"
        if assessment_id:
            try:
                history_result = (
                    client.table("doctor_feedback_history")
                    .select(
                        "id, assessment_id, doctor_id, "
                        "doctor_feedback, corrected_urgency, "
                        "correction_reason, reviewed_at"
                    )
                    .eq("assessment_id", assessment_id)
                    .eq("doctor_id", str(user.id))
                    .order("reviewed_at", desc=True)
                    .execute()
                )
                feedback_history = history_result.data or []
                if feedback_history:
                    doctor_profile_rows = (
                        client.table("staff_profiles")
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
                    for item in feedback_history:
                        item["doctor_name"] = doctor_name
                feedback_history_status = "AVAILABLE"
            except Exception as history_error:
                # Prior triage feedback is optional context. A missing SELECT
                # grant on this legacy table must not hide the assigned patient,
                # visit, observations, or separate research prediction.
                print("DOCTOR OPTIONAL FEEDBACK HISTORY UNAVAILABLE:", repr(history_error))
                feedback_history_status = "UNAVAILABLE"
                optional_warnings.append(
                    "Earlier clinical triage feedback history could not be loaded. "
                    "This does not prevent the assigned patient, visit, symptoms, vitals, or observations from loading."
                )

        return jsonify({
            "assignment": assignment,
            "patient": patient,
            "visit": visit,
            "prediction": prediction,
            "prediction_status": prediction_status,
            "symptoms": symptoms,
            "vital_signs": vital_signs,
            "assessment_session_id": assessment_session_id,
            "symptoms_status": (
                "UNSCOPED_LEGACY_ASSIGNMENT" if not assessment_session_id
                else "AVAILABLE" if symptoms else "NOT_RECORDED"
            ),
            "vital_signs_status": (
                "UNSCOPED_LEGACY_ASSIGNMENT" if not assessment_session_id
                else "AVAILABLE" if vital_signs else "NOT_RECORDED"
            ),
            "assessment_id": assessment_id,
            "clinical_observations": observations,
            "triage_assessment": triage_assessment,
            "triage_result_trace": triage_result_trace,
            "triage_result_status": triage_result_status,
            "triage_assessment_status": (
                "AVAILABLE" if triage_assessment is not None else "NOT_SAVED"
            ),
            "medical_history": medical_history,
            "feedback_history": feedback_history,
            "feedback_history_status": feedback_history_status,
            "optional_warnings": optional_warnings,
            "ai_assessment_saved": triage_assessment is not None,
            "message": (
                "Saved clinical assessment retrieved"
                if triage_assessment
                else "Clinical observations retrieved. No saved AI assessment is available for this session."
            )
        }), 200

    except Exception as exc:
        print("DOCTOR CLINICAL RECORD ERROR:", repr(exc))

        return jsonify({
            "error": "Unable to retrieve the assigned clinical record"
        }), 500
