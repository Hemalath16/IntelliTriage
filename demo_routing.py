"""Academic-only doctor routing for IntelliTriage test accounts.

This module is deliberately separate from clinically approved routing.
Mappings created here are demonstration configuration, not clinical guidance.
"""
from datetime import datetime, timezone
import re
import traceback
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import availability_label, schedule_is_active


demo_routing_bp = Blueprint("demo_routing", __name__)
DEMO_NOTICE = (
    "ACADEMIC DEMONSTRATION ONLY. This routing is configured for project testing, "
    "is not clinically validated, and must not be used for real patient-care decisions."
)


def _uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _key(value):
    if not isinstance(value, str):
        return None
    normalized = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return normalized or None


def _staff_context(allowed_roles):
    user, error = verify_user()
    if error:
        return None, None, None, None, (jsonify({"error": error}), 401)

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer ") or not auth_header.split(" ", 1)[1].strip():
        return None, None, None, None, (jsonify({"error": "Authentication token is required"}), 401)

    try:
        admin = get_admin_client()
        role_row = (
            admin.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
            .data or {}
        )
        role = str(role_row.get("role") or "").lower()
        if role not in allowed_roles:
            return None, None, None, None, (jsonify({"error": "Your role is not authorized for this demo-routing operation"}), 403)

        profile = (
            admin.table("staff_profiles")
            .select("user_id, role, approval_status, full_name, specialization")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
            .data or {}
        )
        if (
            str(profile.get("role") or "").lower() != role
            or str(profile.get("approval_status") or "").lower() != "approved"
        ):
            return None, None, None, None, (jsonify({"error": "An approved staff profile is required"}), 403)
        return user, role, profile, admin, None
    except Exception as exc:
        print("DEMO ROUTING AUTH ERROR:", repr(exc))
        traceback.print_exc()
        return None, None, None, None, (jsonify({"error": "Unable to verify staff permissions"}), 500)


def _active_doctors_by_speciality(admin, specialities):
    normalized = {str(item or "").strip().casefold() for item in specialities if str(item or "").strip()}
    if not normalized:
        return {}

    doctor_rows = (
        admin.table("staff_profiles")
        .select("user_id, full_name, staff_code, specialization, role, approval_status")
        .eq("role", "doctor")
        .eq("approval_status", "approved")
        .execute()
        .data or []
    )
    doctors = [
        row for row in doctor_rows
        if str(row.get("specialization") or "").strip().casefold() in normalized
        and row.get("user_id")
    ]
    doctor_ids = [str(row["user_id"]) for row in doctors]
    availability_by_id = {}
    schedules_by_id = {}
    if doctor_ids:
        availability_rows = (
            admin.table("doctor_availability")
            .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
            .in_("doctor_user_id", doctor_ids)
            .execute()
            .data or []
        )
        availability_by_id = {str(row["doctor_user_id"]): row for row in availability_rows}
        schedule_rows = (
            admin.table("doctor_schedules")
            .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
            .in_("doctor_user_id", doctor_ids)
            .eq("is_active", True)
            .execute()
            .data or []
        )
        for row in schedule_rows:
            schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)

    now = datetime.now(timezone.utc)
    grouped = {}
    for doctor in doctors:
        doctor_id = str(doctor["user_id"])
        availability = availability_by_id.get(doctor_id)
        status = availability_label(availability)
        active_shift = any(
            schedule_is_active(item, now)
            for item in schedules_by_id.get(doctor_id, [])
        )
        item = {
            **doctor,
            "availability_status": status,
            "expected_available_at": (availability or {}).get("expected_available_at"),
            "schedule_active_now": active_shift,
            "demo_routing_status": "AVAILABLE_NOW" if status == "AVAILABLE" and active_shift else "NOT_AVAILABLE_NOW",
        }
        grouped.setdefault(str(doctor.get("specialization") or "").strip().casefold(), []).append(item)

    for key in grouped:
        grouped[key].sort(key=lambda item: str(item.get("full_name") or "").casefold())
    return grouped


@demo_routing_bp.get("/api/doctor/demo-routing/mappings")
def list_my_demo_mappings():
    user, role, profile, admin, failure = _staff_context({"doctor"})
    if failure:
        return failure
    rows = (
        admin.table("demo_specialty_routes")
        .select("id, presentation_key, display_name, department, speciality, is_active, created_at, updated_at")
        .eq("created_by", str(user.id))
        .order("created_at", desc=True)
        .execute()
        .data or []
    )
    return jsonify({"mappings": rows, "mode": "ACADEMIC_DEMO_ONLY", "notice": DEMO_NOTICE}), 200


@demo_routing_bp.post("/api/doctor/demo-routing/mappings")
def create_demo_mapping():
    user, role, profile, admin, failure = _staff_context({"doctor"})
    if failure:
        return failure

    speciality = str(profile.get("specialization") or "").strip()
    if not speciality:
        return jsonify({"error": "Your approved test-doctor profile must have a specialization before creating a demo mapping"}), 409

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required"}), 400

    presentation_key = _key(data.get("presentation_key"))
    display_name = data.get("display_name")
    department = data.get("department")
    if not presentation_key or len(presentation_key) > 160:
        return jsonify({"error": "A valid presentation_key is required"}), 400
    if not isinstance(display_name, str) or not display_name.strip() or len(display_name.strip()) > 200:
        return jsonify({"error": "display_name must contain 1 to 200 characters"}), 400
    if not isinstance(department, str) or not department.strip() or len(department.strip()) > 120:
        return jsonify({"error": "department must contain 1 to 120 characters"}), 400

    record = {
        "presentation_key": presentation_key,
        "display_name": display_name.strip(),
        "department": department.strip(),
        "speciality": speciality,
        "created_by": str(user.id),
        "is_active": True,
    }
    try:
        saved = (
            admin.table("demo_specialty_routes")
            .insert(record)
            .execute()
            .data or []
        )
        if not saved:
            raise RuntimeError("No demo mapping row was returned after insert")
        return jsonify({"message": "Academic demonstration mapping created", "mapping": saved[0], "mode": "ACADEMIC_DEMO_ONLY", "notice": DEMO_NOTICE}), 201
    except Exception as exc:
        message = str(exc).lower()
        if "duplicate key" in message or "unique constraint" in message:
            return jsonify({"error": "This demonstration mapping already exists for this presentation, speciality and department"}), 409
        print("CREATE DEMO ROUTE ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to create academic demonstration mapping"}), 500


@demo_routing_bp.patch("/api/doctor/demo-routing/mappings/<mapping_id>")
def update_demo_mapping(mapping_id):
    user, role, profile, admin, failure = _staff_context({"doctor"})
    if failure:
        return failure
    mapping_id = _uuid(mapping_id)
    if not mapping_id:
        return jsonify({"error": "Invalid mapping ID"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("is_active"), bool):
        return jsonify({"error": "is_active must be true or false"}), 400

    result = (
        admin.table("demo_specialty_routes")
        .update({"is_active": data["is_active"], "updated_at": datetime.now(timezone.utc).isoformat()})
        .eq("id", mapping_id)
        .eq("created_by", str(user.id))
        .execute()
    )
    rows = result.data or []
    if not rows:
        return jsonify({"error": "Demo mapping not found for this doctor"}), 404
    return jsonify({"message": "Academic demonstration mapping updated", "mapping": rows[0], "notice": DEMO_NOTICE}), 200


@demo_routing_bp.post("/api/nurse/demo-routing/recommendations/batch")
def demo_batch_recommendations():
    user, role, profile, admin, failure = _staff_context({"nurse"})
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list) or not data["candidates"]:
        return jsonify({"error": "candidates must be a non-empty list"}), 400
    if len(data["candidates"]) > 20:
        return jsonify({"error": "A maximum of 20 candidates is allowed"}), 400

    candidates = []
    seen = set()
    for entry in data["candidates"]:
        if isinstance(entry, str):
            raw_key, label = entry, entry
        elif isinstance(entry, dict):
            raw_key = entry.get("presentation_key")
            label = entry.get("display_name") or entry.get("condition") or raw_key
        else:
            return jsonify({"error": "Each candidate must be a string or an object with presentation_key"}), 400
        key = _key(raw_key)
        if not key or len(key) > 160:
            return jsonify({"error": "Every candidate must have a valid presentation_key"}), 400
        if key not in seen:
            seen.add(key)
            candidates.append({"presentation_key": key, "display_name": str(label or key).strip()[:200]})

    try:
        keys = [item["presentation_key"] for item in candidates]
        mapping_rows = (
            admin.table("demo_specialty_routes")
            .select("id, presentation_key, display_name, department, speciality, is_active")
            .in_("presentation_key", keys)
            .eq("is_active", True)
            .execute()
            .data or []
        )
        mappings_by_key = {}
        for row in mapping_rows:
            mappings_by_key.setdefault(str(row["presentation_key"]).casefold(), []).append(row)

        group_store = {}
        candidate_results = []
        for candidate in candidates:
            mappings = mappings_by_key.get(candidate["presentation_key"].casefold(), [])
            if not mappings:
                candidate_results.append({**candidate, "mapping_status": "AWAITING_DEMO_MAPPING"})
                continue
            candidate_results.append({**candidate, "mapping_status": "DEMO_CONFIGURED"})
            for mapping in mappings:
                speciality = str(mapping.get("speciality") or "").strip()
                department = str(mapping.get("department") or "").strip()
                if not speciality or not department:
                    continue
                group_key = f"{speciality.casefold()}::{department.casefold()}"
                group = group_store.setdefault(group_key, {
                    "speciality": speciality,
                    "department": department,
                    "departments": [department],
                    "candidate_keys": [],
                    "presentations": [],
                    "demo_only": True,
                    "routing_tier": "DEMO_ONLY_NOT_CLINICALLY_VALIDATED",
                    "priority_status": "NOT_APPLICABLE_IN_DEMO_MODE",
                })
                if candidate["presentation_key"] not in group["candidate_keys"]:
                    group["candidate_keys"].append(candidate["presentation_key"])
                    group["presentations"].append({
                        **candidate,
                        "display_name": mapping.get("display_name") or candidate["display_name"],
                    })

        groups = list(group_store.values())
        doctor_groups = _active_doctors_by_speciality(admin, [item["speciality"] for item in groups])
        now = datetime.now(timezone.utc).isoformat()
        for group in groups:
            doctors = doctor_groups.get(group["speciality"].casefold(), [])
            group["available_doctors"] = [item for item in doctors if item["demo_routing_status"] == "AVAILABLE_NOW"]
            group["other_doctors"] = [item for item in doctors if item["demo_routing_status"] != "AVAILABLE_NOW"]
            group["recommendation_status"] = "MATCHED" if group["available_doctors"] else "NO_CURRENTLY_AVAILABLE_DOCTOR"
            group["requires_nurse_confirmation"] = True

        configured = sum(1 for item in candidate_results if item["mapping_status"] == "DEMO_CONFIGURED")
        status = "DEMO_ROUTES_READY" if configured == len(candidate_results) else ("PARTIALLY_CONFIGURED" if configured else "AWAITING_DEMO_MAPPING")
        return jsonify({
            "recommendation_status": status,
            "routing_mode": "ACADEMIC_DEMO_ONLY",
            "mapping_completeness": "COMPLETE" if configured == len(candidate_results) else "PARTIAL" if configured else "UNMAPPED",
            "candidate_results": candidate_results,
            "recommendation_groups": groups,
            "primary_speciality": None,
            "primary_recommendation": None,
            "secondary_recommendations": groups,
            "priority_basis": "NOT_APPLICABLE_IN_DEMO_MODE",
            "model_scores_used_for_speciality_priority": False,
            "requires_nurse_confirmation": True,
            "availability_checked_at": now,
            "notice": DEMO_NOTICE,
        }), 200
    except Exception as exc:
        print("DEMO BATCH RECOMMENDATIONS ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to generate academic demo doctor recommendations"}), 500


@demo_routing_bp.post("/api/nurse/demo-routing/assignments")
def create_demo_assignment():
    user, role, profile, admin, failure = _staff_context({"nurse"})
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required"}), 400

    patient_id = _uuid(data.get("patient_id"))
    visit_id = _uuid(data.get("visit_id"))
    doctor_user_id = _uuid(data.get("doctor_user_id"))
    assessment_id = _uuid(data.get("assessment_id")) if data.get("assessment_id") else None
    speciality = data.get("speciality")
    department = data.get("department")
    raw_keys = data.get("presentation_keys")
    if raw_keys is None:
        raw_keys = [data.get("presentation_key")]
    if not patient_id or not visit_id or not doctor_user_id:
        return jsonify({"error": "Valid patient_id, visit_id and doctor_user_id are required"}), 400
    if data.get("assessment_id") and not assessment_id:
        return jsonify({"error": "Invalid assessment_id"}), 400
    if not isinstance(speciality, str) or not speciality.strip() or not isinstance(department, str) or not department.strip():
        return jsonify({"error": "speciality and department are required for the selected demo recommendation"}), 400
    if not isinstance(raw_keys, list) or not raw_keys or len(raw_keys) > 20:
        return jsonify({"error": "presentation_keys must contain 1 to 20 candidates"}), 400

    keys = []
    for raw in raw_keys:
        key = _key(raw)
        if not key or len(key) > 160:
            return jsonify({"error": "Every presentation key must be valid"}), 400
        if key not in keys:
            keys.append(key)

    try:
        mapping_rows = (
            admin.table("demo_specialty_routes")
            .select("presentation_key, department, speciality, is_active")
            .in_("presentation_key", keys)
            .eq("is_active", True)
            .execute()
            .data or []
        )
        wanted_speciality = speciality.strip().casefold()
        wanted_department = department.strip().casefold()
        matching = [
            row for row in mapping_rows
            if str(row.get("speciality") or "").strip().casefold() == wanted_speciality
            and str(row.get("department") or "").strip().casefold() == wanted_department
        ]
        matched_keys = {str(row.get("presentation_key") or "").casefold() for row in matching}
        missing = [key for key in keys if key.casefold() not in matched_keys]
        if missing:
            return jsonify({"error": "Some candidates do not have an active demo mapping for this speciality and department", "unmapped_presentation_keys": missing}), 409

        visit = (
            admin.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .maybe_single()
            .execute()
            .data
        )
        if not visit or str(visit.get("patient_id")) != patient_id:
            return jsonify({"error": "Visit does not belong to the selected patient"}), 400

        if assessment_id:
            assessment = (
                admin.table("triage_assessments")
                .select("id, patient_id, visit_id")
                .eq("id", assessment_id)
                .maybe_single()
                .execute()
                .data
            )
            if not assessment or str(assessment.get("patient_id")) != patient_id or str(assessment.get("visit_id")) != visit_id:
                return jsonify({"error": "Assessment does not belong to the selected patient visit"}), 400

        saved_predictions = (
            admin.table("disease_prediction_demo_results")
            .select("id")
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
            .data or []
        )
        if not saved_predictions:
            return jsonify({"error": "Generate and save the research-only prediction for this visit before requesting a demonstration assignment"}), 409

        doctor = (
            admin.table("staff_profiles")
            .select("user_id, full_name, specialization, approval_status, role")
            .eq("user_id", doctor_user_id)
            .maybe_single()
            .execute()
            .data
        )
        if not doctor or doctor.get("role") != "doctor" or doctor.get("approval_status") != "approved":
            return jsonify({"error": "Selected test doctor is not approved"}), 409
        if str(doctor.get("specialization") or "").strip().casefold() != wanted_speciality:
            return jsonify({"error": "Selected test doctor's specialization does not match the demo mapping"}), 409

        availability = (
            admin.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", doctor_user_id)
            .maybe_single()
            .execute()
            .data
        )
        status = availability_label(availability)
        if status != "AVAILABLE":
            return jsonify({"error": "Selected test doctor is not currently marked AVAILABLE", "current_availability": status}), 409
        schedules = (
            admin.table("doctor_schedules")
            .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
            .eq("doctor_user_id", doctor_user_id)
            .eq("is_active", True)
            .execute()
            .data or []
        )
        if not any(schedule_is_active(row, datetime.now(timezone.utc)) for row in schedules):
            return jsonify({"error": "Selected test doctor has no active schedule right now"}), 409

        duplicate = (
            admin.table("doctor_assignments")
            .select("id")
            .eq("doctor_user_id", doctor_user_id)
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
            .limit(1)
            .execute()
            .data or []
        )
        if duplicate:
            return jsonify({"error": "An active assignment already exists for this patient visit and doctor"}), 409

        reason = (
            "ACADEMIC_DEMO_ONLY: demonstration mapping configured for project workflow testing; "
            "not clinically validated. Candidates: " + ", ".join(keys)
        )[:1000]
        record = {
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "doctor_user_id": doctor_user_id,
            "speciality": speciality.strip(),
            "department": department.strip(),
            "presentation_key": keys[0],
            "routing_reason": reason,
            "availability_status_at_assignment": status,
            "assignment_status": "REQUESTED",
            "assigned_by": str(user.id),
        }
        saved = admin.table("doctor_assignments").insert(record).execute().data or []
        if not saved:
            raise RuntimeError("No assignment was returned after insert")
        return jsonify({
            "message": "Academic demonstration assignment request created. Doctor confirmation is required.",
            "assignment": saved[0],
            "routing_mode": "ACADEMIC_DEMO_ONLY",
            "notice": DEMO_NOTICE,
        }), 201
    except Exception as exc:
        message = str(exc).lower()
        if "duplicate key" in message or "unique constraint" in message:
            return jsonify({"error": "An active assignment already exists for this patient visit and doctor"}), 409
        print("CREATE DEMO ASSIGNMENT ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to create academic demonstration assignment"}), 500
