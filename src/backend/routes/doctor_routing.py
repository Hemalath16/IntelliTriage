from datetime import datetime, timezone
import re
import traceback
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import availability_label, schedule_is_active
from services.triage_result_visibility_service import (
    is_approved_final_classification,
)


doctor_routing_bp = Blueprint("doctor_routing", __name__)


def _execute_checked(query, operation):
    """Execute a Supabase query and fail with a useful operation label."""
    response = query.execute()
    if response is None:
        raise RuntimeError(
            f"Supabase returned None while executing: {operation}"
        )
    if not hasattr(response, "data"):
        raise RuntimeError(
            f"Supabase returned an invalid response while executing: {operation}"
        )
    return response


def _context():
    user, error = verify_user()
    if error:
        return None, None, None, (jsonify({"error": error}), 401)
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
        if role not in {"nurse", "doctor"}:
            return None, None, None, (jsonify({"error": "Nurse or doctor access required"}), 403)
        profile = (
            client.table("staff_profiles")
            .select("approval_status")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute().data or {}
        )
        if profile.get("approval_status") != "approved":
            return None, None, None, (jsonify({"error": "Approved staff profile required"}), 403)
        return user, role, client, None
    except Exception as exc:
        print("DOCTOR ROUTING AUTH ERROR:", repr(exc))
        return None, None, None, (jsonify({"error": "Unable to verify staff permissions"}), 500)


def _uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _approved_mapping(client, presentation_key):
    # Keep mapping lookup consistent across batch recommendations, single
    # recommendations, and assignment creation.
    normalized_key = _normalize_presentation_key(presentation_key)
    if not normalized_key:
        return None

    result = _execute_checked(
        client.table("clinical_specialty_routes")
        .select("id, presentation_key, department, speciality, source_reference")
        .eq("presentation_key", normalized_key)
        .eq("approval_status", "APPROVED")
        .eq("is_active", True)
        .maybe_single(),
        "approved speciality mapping lookup (clinical_specialty_routes)",
    )
    return result.data


@doctor_routing_bp.get("/api/nurse/clinical-routes")
def list_approved_clinical_routes():
    user, role, client, failure = _context()
    if failure:
        return failure
    try:
        result = (
            client.table("clinical_specialty_routes")
            .select(
                "presentation_key, department, speciality, "
                "source_reference, approved_at, approved_by"
            )
            .eq("approval_status", "APPROVED")
            .eq("is_active", True)
            .order("presentation_key")
            .execute()
        )
        return jsonify({"routes": result.data or []}), 200
    except Exception as exc:
        print("LIST APPROVED ROUTES ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve approved speciality routes"}), 500


def _normalize_presentation_key(value):
    """Match the frontend slugifyPresentation() implementation."""
    if not isinstance(value, str):
        return None
    normalized = re.sub(r"[^a-z0-9]+", "_", value.strip().lower())
    normalized = normalized.strip("_")
    return normalized or None


@doctor_routing_bp.post("/api/doctor/clinical-route-priorities")
def approve_clinical_route_priority():
    """Save an evidence-backed priority for a previously approved route.

    Rank 1 is the highest priority. Only an approved doctor whose registered
    specialization matches the route can approve its priority. This prevents
    model scores or arbitrary sorting from determining the primary speciality.
    """
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "doctor":
        return jsonify({"error": "Only approved doctors can approve clinical route priorities"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    presentation_key = _normalize_presentation_key(data.get("presentation_key"))
    priority_rank = data.get("priority_rank")
    priority_reason = data.get("priority_reason")
    source_reference = data.get("source_reference")

    if not presentation_key or len(presentation_key) > 160:
        return jsonify({"error": "A valid presentation_key is required"}), 400
    if isinstance(priority_rank, bool) or not isinstance(priority_rank, int) or not 1 <= priority_rank <= 20:
        return jsonify({"error": "priority_rank must be an integer from 1 (highest) to 20"}), 400
    if not isinstance(priority_reason, str) or len(priority_reason.strip()) < 10 or len(priority_reason.strip()) > 1000:
        return jsonify({"error": "A clinical priority reason of 10 to 1000 characters is required"}), 400
    if not isinstance(source_reference, str) or not source_reference.strip() or len(source_reference.strip()) > 1000:
        return jsonify({"error": "A clinical protocol/source reference is required"}), 400
    if data.get("clinical_review_confirmed") is not True:
        return jsonify({"error": "Explicit clinical review confirmation is required"}), 400

    try:
        mapping_result = _execute_checked(
            client.table("clinical_specialty_routes")
            .select("presentation_key, speciality, approval_status, is_active")
            .eq("presentation_key", presentation_key)
            .eq("approval_status", "APPROVED")
            .eq("is_active", True)
            .maybe_single(),
            "approved clinical route lookup before priority approval",
        )
        mapping = mapping_result.data
        if not mapping:
            return jsonify({"error": "An active, approved speciality mapping is required before its priority can be approved"}), 409

        profile_result = _execute_checked(
            client.table("staff_profiles")
            .select("role, approval_status, specialization")
            .eq("user_id", str(user.id))
            .maybe_single(),
            "reviewing doctor profile lookup",
        )
        profile = profile_result.data or {}
        doctor_speciality = str(profile.get("specialization") or "").strip()
        mapped_speciality = str(mapping.get("speciality") or "").strip()
        if (
            profile.get("role") != "doctor"
            or profile.get("approval_status") != "approved"
            or not doctor_speciality
            or doctor_speciality.casefold() != mapped_speciality.casefold()
        ):
            return jsonify({"error": "Only an approved doctor in the mapped speciality can approve its routing priority"}), 403

        now = datetime.now(timezone.utc).isoformat()
        priority_data = {
            "presentation_key": presentation_key,
            "priority_rank": priority_rank,
            "priority_reason": priority_reason.strip(),
            "source_reference": source_reference.strip(),
            "approved_by": str(user.id),
            "approved_at": now,
            "is_active": True,
            "updated_at": now,
        }
        existing_result = _execute_checked(
            client.table("clinical_specialty_route_priorities")
            .select("presentation_key")
            .eq("presentation_key", presentation_key)
            .maybe_single(),
            "existing clinical route priority lookup",
        )
        if existing_result.data:
            saved_result = _execute_checked(
                client.table("clinical_specialty_route_priorities")
                .update(priority_data)
                .eq("presentation_key", presentation_key),
                "update clinician-approved route priority",
            )
        else:
            saved_result = _execute_checked(
                client.table("clinical_specialty_route_priorities")
                .insert(priority_data),
                "insert clinician-approved route priority",
            )

        saved_rows = saved_result.data or []
        if not saved_rows:
            return jsonify({"error": "Priority was not saved. Refresh the route and check whether another reviewer changed it."}), 409
        return jsonify({
            "message": "Clinically reviewed speciality priority saved.",
            "priority": saved_rows[0],
        }), 201
    except Exception as exc:
        print("APPROVE CLINICAL ROUTE PRIORITY ERROR:", repr(exc))
        error_text = str(exc).lower()
        if "duplicate key" in error_text or "unique constraint" in error_text:
            return jsonify({"error": "A priority record already exists for this presentation. Refresh and retry."}), 409
        return jsonify({"error": "Unable to save the clinical route priority"}), 500


def _apply_clinical_priority(groups):
    """Apply only clinician-approved ranks; never infer priority from ML scores."""
    if not groups:
        return None, [], [], "NO_APPROVED_SPECIALITY_GROUPS"

    if any(group.get("routing_priority") is None for group in groups):
        for group in groups:
            group["routing_tier"] = "REQUIRES_CLINICAL_PRIORITY_REVIEW"
        return None, [], [], "REQUIRES_CLINICAL_PRIORITY_REVIEW"

    highest_rank = min(group["routing_priority"] for group in groups)
    highest_groups = [group for group in groups if group["routing_priority"] == highest_rank]
    secondary_groups = [group for group in groups if group["routing_priority"] != highest_rank]

    if len(highest_groups) != 1:
        for group in highest_groups:
            group["routing_tier"] = "TIED_PRIMARY_REVIEW"
        for group in secondary_groups:
            group["routing_tier"] = "SECONDARY"
        return None, secondary_groups, highest_groups, "TIED_APPROVED_PRIORITY_REQUIRES_CLINICAL_REVIEW"

    primary = highest_groups[0]
    primary["routing_tier"] = "PRIMARY"
    for group in secondary_groups:
        group["routing_tier"] = "SECONDARY"
    secondary_groups.sort(key=lambda item: (item["routing_priority"], item["speciality"].casefold()))
    return primary, secondary_groups, [], "CLINICIAN_APPROVED_PRIORITY"


@doctor_routing_bp.post("/api/nurse/doctor-recommendations/batch")
def recommend_doctors_for_candidates():
    """Group multiple model candidates by approved speciality mappings.

    The model's scores are not used to decide a primary speciality. Only
    active, approved rows in clinical_specialty_routes can produce a group.
    """
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "nurse":
        return jsonify({"error": "Only nurses can request nurse-facing doctor recommendations"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    raw_candidates = data.get("candidates")
    if not isinstance(raw_candidates, list) or not raw_candidates:
        return jsonify({
            "error": "candidates must be a non-empty list of presentation keys or objects containing presentation_key"
        }), 400
    if len(raw_candidates) > 20:
        return jsonify({"error": "A maximum of 20 prediction candidates can be routed at one time"}), 400

    candidates = []
    seen_keys = set()
    for entry in raw_candidates:
        if isinstance(entry, str):
            raw_key = entry
            display_name = entry.strip()
        elif isinstance(entry, dict):
            raw_key = entry.get("presentation_key")
            display_name = entry.get("display_name") or entry.get("label") or entry.get("disease") or raw_key
        else:
            return jsonify({"error": "Each candidate must be a presentation-key string or an object"}), 400

        key = _normalize_presentation_key(raw_key)
        if not key or len(key) > 160:
            return jsonify({"error": "Every candidate must contain a valid presentation_key of at most 160 characters"}), 400
        if key in seen_keys:
            continue
        seen_keys.add(key)
        candidates.append({
            "presentation_key": key,
            "display_name": str(display_name or key).strip()[:200],
        })

    if not candidates:
        return jsonify({"error": "No valid unique candidates were supplied"}), 400

    try:
        keys = [item["presentation_key"] for item in candidates]
        mapping_result = _execute_checked(
            client.table("clinical_specialty_routes")
            .select("id, presentation_key, department, speciality, source_reference")
            .in_("presentation_key", keys)
            .eq("approval_status", "APPROVED")
            .eq("is_active", True),
            "approved speciality mappings lookup for prediction candidates",
        )
        mapping_by_key = {
            str(row.get("presentation_key") or "").casefold(): row
            for row in (mapping_result.data or [])
            if row.get("presentation_key")
        }
        priority_result = _execute_checked(
            client.table("clinical_specialty_route_priorities")
            .select("presentation_key, priority_rank, priority_reason, source_reference, approved_by, approved_at")
            .in_("presentation_key", keys)
            .eq("is_active", True),
            "clinician-approved speciality priority lookup for prediction candidates",
        )
        priority_by_key = {
            str(row.get("presentation_key") or "").casefold(): row
            for row in (priority_result.data or [])
            if row.get("presentation_key")
        }

        candidate_results = []
        group_store = {}
        for candidate in candidates:
            key = candidate["presentation_key"]
            mapping = mapping_by_key.get(key.casefold())
            if not mapping:
                candidate_results.append({
                    **candidate,
                    "mapping_status": "AWAITING_CLINICAL_MAPPING",
                })
                continue

            speciality = str(mapping.get("speciality") or "").strip()
            department = str(mapping.get("department") or "").strip()
            if not speciality or not department:
                candidate_results.append({
                    **candidate,
                    "mapping_status": "INVALID_APPROVED_MAPPING",
                })
                continue

            # Keep each approved speciality + department pair separate.
            # Assignment creation intentionally rejects groups that span departments.
            group_key = f"{speciality.casefold()}::{department.casefold()}"
            group = group_store.setdefault(group_key, {
                "department": department,
                "departments": [department],
                "speciality": speciality,
                "candidate_keys": [],
                "presentations": [],
                "_priority_ranks": [],
                "priority_evidence": [],
            })
            if department not in group["departments"]:
                group["departments"].append(department)
            group["department"] = (
                group["departments"][0] if len(group["departments"]) == 1 else None
            )
            group["candidate_keys"].append(key)
            priority = priority_by_key.get(key.casefold())
            rank = priority.get("priority_rank") if priority else None
            group["_priority_ranks"].append(rank)
            if priority:
                group["priority_evidence"].append({
                    "presentation_key": key,
                    "priority_rank": rank,
                    "priority_reason": priority.get("priority_reason"),
                    "source_reference": priority.get("source_reference"),
                    "approved_by": priority.get("approved_by"),
                    "approved_at": priority.get("approved_at"),
                })
            group["presentations"].append({
                **candidate,
                "department": department,
                "source_reference": mapping.get("source_reference"),
                "routing_priority": rank,
            })
            candidate_results.append({
                **candidate,
                "mapping_status": "APPROVED",
                "department": department,
                "speciality": speciality,
                "routing_priority": rank,
                "priority_status": "APPROVED" if priority else "REQUIRES_CLINICAL_REVIEW",
            })

        groups = list(group_store.values())
        for group in groups:
            ranks = group.pop("_priority_ranks", [])
            # A group is prioritized only when every mapped candidate in it
            # has an approved priority record. The best approved rank wins.
            group["routing_priority"] = min(ranks) if ranks and all(rank is not None for rank in ranks) else None
            if group["routing_priority"] is not None:
                group["priority_status"] = "APPROVED"
            else:
                group["priority_status"] = "REQUIRES_CLINICAL_REVIEW"
        groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold(), item["department"].casefold()))

        all_specialities = {group["speciality"].casefold() for group in groups}
        doctor_profiles = []
        if all_specialities:
            doctor_result = _execute_checked(
                client.table("staff_profiles")
                .select("user_id, staff_code, full_name, qualification, specialization")
                .eq("role", "doctor")
                .eq("approval_status", "approved"),
                "approved doctor profiles lookup for mapped specialities",
            )
            doctor_profiles = [
                doctor for doctor in (doctor_result.data or [])
                if str(doctor.get("specialization") or "").strip().casefold() in all_specialities
            ]

        doctor_ids = [str(doctor["user_id"]) for doctor in doctor_profiles if doctor.get("user_id")]
        availability_by_id = {}
        schedules_by_id = {}
        active_assignment_counts = {}
        if doctor_ids:
            availability_result = _execute_checked(
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", doctor_ids),
                "doctor availability lookup for mapped specialities",
            )
            availability_by_id = {
                str(row["doctor_user_id"]): row
                for row in (availability_result.data or [])
                if row.get("doctor_user_id")
            }

            schedule_result = _execute_checked(
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .in_("doctor_user_id", doctor_ids)
                .eq("is_active", True),
                "active doctor schedules lookup for mapped specialities",
            )
            for row in schedule_result.data or []:
                schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)

            assignment_result = _execute_checked(
                client.table("doctor_assignments")
                .select("doctor_user_id, assignment_status")
                .in_("doctor_user_id", doctor_ids)
                .in_("assignment_status", ["REQUESTED", "ACCEPTED"]),
                "open doctor assignments lookup for mapped specialities",
            )
            for row in assignment_result.data or []:
                doctor_id = str(row.get("doctor_user_id"))
                active_assignment_counts[doctor_id] = active_assignment_counts.get(doctor_id, 0) + 1

        doctors_by_speciality = {}
        now = datetime.now(timezone.utc)
        for doctor in doctor_profiles:
            doctor_id = str(doctor["user_id"])
            speciality_key = str(doctor.get("specialization") or "").strip().casefold()
            availability = availability_by_id.get(doctor_id)
            status = availability_label(availability)
            schedules = schedules_by_id.get(doctor_id, [])
            active_shift = any(schedule_is_active(schedule, now) for schedule in schedules)
            open_count = active_assignment_counts.get(doctor_id, 0)
            doctor_item = {
                **doctor,
                "availability_status": status,
                "expected_available_at": (availability or {}).get("expected_available_at"),
                "availability_reason": (availability or {}).get("reason"),
                "schedule_active_now": active_shift,
                "has_open_assignment": open_count > 0,
                "open_assignment_count": open_count,
            }
            if status == "AVAILABLE" and active_shift:
                doctor_item["routing_status"] = "AVAILABLE_NOW"
            elif status == "AVAILABLE":
                doctor_item["routing_status"] = "OUTSIDE_ACTIVE_SCHEDULE"
            else:
                doctor_item["routing_status"] = "NOT_AVAILABLE"
            doctors_by_speciality.setdefault(speciality_key, []).append(doctor_item)

        for group in groups:
            speciality_key = group["speciality"].casefold()

            all_doctors = sorted(
                doctors_by_speciality.get(speciality_key, []),
                key=lambda item: (
                    item.get("routing_status") != "AVAILABLE_NOW",
                    item.get("open_assignment_count", 0),
                    str(item.get("full_name") or "").casefold(),
                ),
            )
            group["available_doctors"] = [
                doctor for doctor in all_doctors
                if doctor.get("routing_status") == "AVAILABLE_NOW"
            ]
            group["other_doctors"] = [
                doctor for doctor in all_doctors
                if doctor.get("routing_status") != "AVAILABLE_NOW"
            ]
            group["recommendation_status"] = (
                "MATCHED" if group["available_doctors"] else "NO_CURRENTLY_AVAILABLE_DOCTOR"
            )
            group["requires_nurse_confirmation"] = True

        mapped_count = sum(1 for item in candidate_results if item["mapping_status"] == "APPROVED")
        unmapped_count = len(candidate_results) - mapped_count
        if mapped_count == 0:
            overall_status = "AWAITING_CLINICAL_MAPPING"
            mapping_completeness = "UNMAPPED"
        elif unmapped_count:
            overall_status = "PARTIALLY_MAPPED"
            mapping_completeness = "PARTIAL"
        else:
            overall_status = "ROUTES_READY"
            mapping_completeness = "COMPLETE"

        # Do not choose a primary speciality from only part of the prediction
        # set. Every supplied candidate must have an approved route first.
        if mapping_completeness != "COMPLETE":
            for group in groups:
                group["routing_tier"] = "REQUIRES_MAPPING_REVIEW"
            primary_group = None
            secondary_groups = []
            priority_review_groups = []
            priority_decision = "INCOMPLETE_CANDIDATE_MAPPING_REQUIRES_REVIEW"
        else:
            primary_group, secondary_groups, priority_review_groups, priority_decision = _apply_clinical_priority(groups)

        return jsonify({
            "recommendation_status": overall_status,
            "mapping_completeness": mapping_completeness,
            "candidate_results": candidate_results,
            "recommendation_groups": groups,
            "primary_speciality": primary_group["speciality"] if primary_group else None,
            "primary_recommendation": primary_group,
            "secondary_recommendations": secondary_groups,
            "priority_review_groups": priority_review_groups,
            "priority_decision": priority_decision,
            "priority_basis": "CLINICIAN_APPROVED_ROUTE_PRIORITY",
            "model_scores_used_for_speciality_priority": False,
            "requires_nurse_confirmation": True,
            "routing_note": (
                "Candidates are grouped only by active, clinically approved mappings. "
                "Primary and secondary specialities are produced only when every candidate has an "
                "approved mapping and each mapping has an evidence-backed clinician-approved priority. "
                "Model scores are not used for speciality priority. Emergency escalation must follow "
                "the saved clinical triage assessment and the approved emergency workflow."
            ),
            "availability_checked_at": now.isoformat(),
        }), 200

    except Exception as exc:
        print("BATCH DOCTOR RECOMMENDATION ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to generate grouped doctor recommendations"}), 500


@doctor_routing_bp.post("/api/nurse/doctor-recommendations")
def recommend_doctors():
    """Recommend approved, currently available doctors; existing assignments do not exclude them."""
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "nurse":
        return jsonify({"error": "Only nurses can request nurse-facing doctor recommendations"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400
    key = data.get("presentation_key")
    if not isinstance(key, str) or not key.strip():
        return jsonify({"error": "An approved presentation_key is required"}), 400

    try:
        mapping = _approved_mapping(client, key)
        if not mapping:
            return jsonify({
                "recommendation_status": "AWAITING_CLINICAL_MAPPING",
                "message": "No active, clinically approved speciality mapping exists for this presentation.",
                "available_doctors": [],
                "other_doctors": [],
            }), 200

        doctor_result = _execute_checked(
            client.table("staff_profiles")
            .select("user_id, staff_code, full_name, qualification, specialization")
            .eq("role", "doctor")
            .eq("approval_status", "approved"),
            "approved doctor profiles lookup (staff_profiles)",
        )
        candidates = [
            doctor for doctor in (doctor_result.data or [])
            if str(doctor.get("specialization") or "").strip().casefold()
            == str(mapping.get("speciality") or "").strip().casefold()
        ]

        ids = [str(row["user_id"]) for row in candidates]
        avail_by_id = {}
        schedules_by_id = {}
        active_assignment_counts = {}
        if ids:
            avail_result = _execute_checked(
                client.table("doctor_availability")
                .select("doctor_user_id, availability_status, expected_available_at, reason, updated_at")
                .in_("doctor_user_id", ids),
                "doctor availability lookup (doctor_availability)",
            )
            avail_by_id = {str(row["doctor_user_id"]): row for row in (avail_result.data or [])}
            schedule_result = _execute_checked(
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .in_("doctor_user_id", ids)
                .eq("is_active", True),
                "active doctor schedules lookup (doctor_schedules)",
            )
            for row in schedule_result.data or []:
                schedules_by_id.setdefault(str(row["doctor_user_id"]), []).append(row)
            active_assignment_result = _execute_checked(
                client.table("doctor_assignments")
                .select("doctor_user_id, assignment_status")
                .in_("doctor_user_id", ids)
                .in_("assignment_status", ["REQUESTED", "ACCEPTED"]),
                "open assignment lookup (doctor_assignments)",
            )
            for row in active_assignment_result.data or []:
                doctor_id = str(row.get("doctor_user_id"))
                active_assignment_counts[doctor_id] = active_assignment_counts.get(doctor_id, 0) + 1

        available, other = [], []
        now = datetime.now(timezone.utc)
        for doctor in candidates:
            doctor_id = str(doctor["user_id"])
            availability = avail_by_id.get(doctor_id)
            status = availability_label(availability)
            active_shift = any(
                schedule_is_active(schedule, now)
                for schedule in schedules_by_id.get(doctor_id, [])
            )
            open_count = active_assignment_counts.get(doctor_id, 0)
            item = {
                **doctor,
                "availability_status": status,
                "expected_available_at": (availability or {}).get("expected_available_at"),
                "availability_reason": (availability or {}).get("reason"),
                "schedule_active_now": active_shift,
                "has_open_assignment": open_count > 0,
                "open_assignment_count": open_count,
            }
            # Existing assignments are informational only. Multiple patients
            # may be routed to the same doctor while the doctor remains
            # explicitly AVAILABLE and has an active duty schedule.
            if status == "AVAILABLE" and active_shift:
                available.append(item)
            else:
                if status == "AVAILABLE" and not schedules_by_id.get(doctor_id):
                    item["routing_note"] = "No active schedule is recorded."
                elif status == "AVAILABLE":
                    item["routing_note"] = "Doctor is marked available but is outside a recorded active shift."
                else:
                    item["routing_note"] = "Doctor is not currently marked as available."
                other.append(item)

        return jsonify({
            "recommendation_status": "MATCHED" if available else "NO_CURRENTLY_AVAILABLE_DOCTOR",
            "mapping": mapping,
            "available_doctors": available,
            "other_doctors": other,
            "requires_nurse_confirmation": True,
            "availability_checked_at": now.isoformat(),
        }), 200
    except Exception as exc:
        print("DOCTOR RECOMMENDATION ERROR:", repr(exc))
        print("DOCTOR RECOMMENDATION TRACEBACK:")
        traceback.print_exc()
        return jsonify({"error": "Unable to generate doctor recommendations"}), 500


@doctor_routing_bp.post("/api/nurse/doctor-assignments")
def request_doctor_assignment():
    """Create a request while allowing multiple patient visits per doctor."""
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "nurse":
        return jsonify({"error": "Only nurses can request a doctor assignment"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    patient_id = _uuid(data.get("patient_id"))
    visit_id = _uuid(data.get("visit_id"))
    doctor_user_id = _uuid(data.get("doctor_user_id"))
    raw_assessment_id = data.get("assessment_id")
    assessment_id = _uuid(raw_assessment_id) if raw_assessment_id else None
    raw_session_id = data.get("assessment_session_id")
    assessment_session_id = _uuid(raw_session_id) if raw_session_id else None
    raw_presentation_keys = data.get("presentation_keys")
    if raw_presentation_keys is None:
        raw_presentation_keys = [data.get("presentation_key")]
    if not isinstance(raw_presentation_keys, list) or not raw_presentation_keys or len(raw_presentation_keys) > 20:
        return jsonify({"error": "presentation_keys must be a non-empty list containing at most 20 candidates"}), 400

    presentation_keys = []
    for raw_key in raw_presentation_keys:
        normalized_key = _normalize_presentation_key(raw_key)
        if not normalized_key or len(normalized_key) > 160:
            return jsonify({"error": "Every presentation key must be valid and at most 160 characters"}), 400
        if normalized_key not in presentation_keys:
            presentation_keys.append(normalized_key)
    presentation_key = presentation_keys[0]

    if not patient_id or not visit_id or not doctor_user_id:
        return jsonify({"error": "Valid patient_id, visit_id and doctor_user_id are required"}), 400
    if raw_assessment_id and not assessment_id:
        return jsonify({"error": "A valid assessment_id is required when supplied"}), 400
    if raw_session_id and not assessment_session_id:
        return jsonify({"error": "A valid assessment_session_id is required when supplied"}), 400
    if not assessment_session_id:
        return jsonify({"error": "An assessment_session_id is required to create a session-scoped assignment"}), 400
    if assessment_session_id and assessment_id and assessment_session_id != assessment_id:
        return jsonify({"error": "assessment_id and assessment_session_id must identify the same assessment"}), 400
    assessment_session_id = assessment_session_id or assessment_id

    try:
        prediction_query = (
            client.table("disease_prediction_demo_results")
            .select("id, prediction_output, assessment_session_id")
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
        )
        if assessment_session_id:
            prediction_query = prediction_query.eq("assessment_session_id", assessment_session_id)
        latest_prediction_rows = (
            prediction_query.order("created_at", desc=True).limit(1).execute().data or []
        )
        if not latest_prediction_rows:
            return jsonify({
                "error": "Generate and save a research prediction for this patient visit before requesting doctor assignment."
            }), 409

        latest_output = latest_prediction_rows[0].get("prediction_output")
        if not isinstance(latest_output, list):
            return jsonify({"error": "The saved prediction output is invalid. Generate the prediction again."}), 409

        saved_candidate_keys = {
            _normalize_presentation_key(item.get("condition"))
            for item in latest_output
            if isinstance(item, dict) and item.get("condition")
        }
        saved_candidate_keys.discard(None)
        unverified_keys = [key for key in presentation_keys if key not in saved_candidate_keys]
        if unverified_keys:
            return jsonify({
                "error": "Assignment candidates must come from the latest saved prediction for this patient visit.",
                "unverified_presentation_keys": unverified_keys,
            }), 409

        mapping_result = (
            client.table("clinical_specialty_routes")
            .select("id, presentation_key, department, speciality, source_reference")
            .in_("presentation_key", presentation_keys)
            .eq("approval_status", "APPROVED")
            .eq("is_active", True)
            .execute()
        )
        mapping_by_key = {
            str(row.get("presentation_key") or "").casefold(): row
            for row in (mapping_result.data or [])
            if row.get("presentation_key")
        }
        missing_keys = [key for key in presentation_keys if key.casefold() not in mapping_by_key]
        if missing_keys:
            return jsonify({
                "error": "One or more grouped candidates do not have an active approved speciality mapping",
                "unmapped_presentation_keys": missing_keys,
            }), 409

        grouped_mappings = [mapping_by_key[key.casefold()] for key in presentation_keys]
        mapped_specialities = {str(row.get("speciality") or "").strip().casefold() for row in grouped_mappings}
        mapped_departments = {str(row.get("department") or "").strip().casefold() for row in grouped_mappings}
        if len(mapped_specialities) != 1:
            return jsonify({"error": "All presentation keys in one assignment must map to the same speciality"}), 409
        if len(mapped_departments) != 1:
            return jsonify({"error": "Grouped candidates span multiple departments. Request a clinically reviewed department-specific assignment."}), 409
        mapping = mapping_by_key[presentation_key.casefold()]

        visit_result = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .maybe_single()
            .execute()
        )
        visit = visit_result.data
        if not visit or str(visit.get("patient_id")) != patient_id:
            return jsonify({"error": "Visit does not belong to the selected patient"}), 400

        # If an assessment is supplied, it must belong to this exact patient
        # and visit. This prevents linking an assignment to another patient's
        # assessment or to a different visit belonging to the same patient.
        if assessment_session_id:
            session_result = (
                client.table("assessment_sessions")
                .select("id, patient_id, visit_id, session_status")
                .eq("id", assessment_session_id)
                .maybe_single()
                .execute()
            )
            session = session_result.data
            if session:
                if (
                    str(session.get("patient_id")) != patient_id
                    or str(session.get("visit_id")) != visit_id
                ):
                    return jsonify({"error": "Assessment session does not belong to the selected patient and visit"}), 400
                if session.get("session_status") != "OPEN":
                    return jsonify({"error": "This assessment session is closed"}), 409
            elif assessment_id:
                # Backward compatibility for assignments linked to a saved
                # triage assessment created before assessment_sessions existed.
                assessment_result = (
                    client.table("triage_assessments")
                    .select("id, patient_id, visit_id")
                    .eq("id", assessment_id)
                    .maybe_single()
                    .execute()
                )
                assessment = assessment_result.data
                if not assessment or str(assessment.get("patient_id")) != patient_id or str(assessment.get("visit_id")) != visit_id:
                    return jsonify({"error": "Assessment session does not belong to the selected patient and visit"}), 400
        elif assessment_id:
            assessment_result = (
                client.table("triage_assessments")
                .select("id, patient_id, visit_id")
                .eq("id", assessment_id)
                .maybe_single()
                .execute()
            )
            assessment = assessment_result.data
            if (
                not assessment
                or str(assessment.get("patient_id")) != patient_id
                or str(assessment.get("visit_id")) != visit_id
            ):
                return jsonify({
                    "error": "Assessment does not belong to the selected patient and visit"
                }), 400

        doctor_result = (
            client.table("staff_profiles")
            .select("user_id, full_name, specialization, approval_status, role")
            .eq("user_id", doctor_user_id)
            .maybe_single()
            .execute()
        )
        doctor = doctor_result.data
        if not doctor or doctor.get("role") != "doctor" or doctor.get("approval_status") != "approved":
            return jsonify({"error": "Selected doctor is not an approved doctor"}), 409
        if str(doctor.get("specialization") or "").strip().casefold() != str(mapping.get("speciality") or "").strip().casefold():
            return jsonify({"error": "Selected doctor does not match the approved speciality mapping"}), 409

        availability_result = (
            client.table("doctor_availability")
            .select("availability_status")
            .eq("doctor_user_id", doctor_user_id)
            .maybe_single()
            .execute()
        )
        status = availability_label(availability_result.data)
        if status != "AVAILABLE":
            return jsonify({
                "error": "The selected doctor is no longer marked as available. Refresh recommendations.",
                "current_availability": status,
            }), 409

        schedule_result = (
            client.table("doctor_schedules")
            .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
            .eq("doctor_user_id", doctor_user_id)
            .eq("is_active", True)
            .execute()
        )
        now = datetime.now(timezone.utc)
        if not any(schedule_is_active(row, now) for row in (schedule_result.data or [])):
            return jsonify({"error": "The doctor has no active schedule at this time. Refresh recommendations."}), 409

        # Prevent duplicate active requests for the same doctor and same visit,
        # while allowing that doctor to receive assignments for other patients.
        same_visit_assignment = (
            client.table("doctor_assignments")
            .select("id")
            .eq("doctor_user_id", doctor_user_id)
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .in_("assignment_status", ["REQUESTED", "ACCEPTED"])
            .limit(1)
            .execute()
        )
        if same_visit_assignment.data:
            return jsonify({
                "error": "An active assignment already exists for this patient visit and doctor."
            }), 409

        assignment = {
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "assessment_session_id": assessment_session_id,
            "prediction_result_id": str(latest_prediction_rows[0]["id"]),
            "doctor_user_id": doctor_user_id,
            "speciality": mapping["speciality"],
            "department": mapping["department"],
            "presentation_key": presentation_key,
            "routing_reason": (
                "Matched using an active, clinically approved speciality route and current doctor availability. "
                + "Grouped prediction candidates: " + ", ".join(presentation_keys)
            )[:1000],
            "availability_status_at_assignment": status,
            "assignment_status": "REQUESTED",
            "assigned_by": str(user.id),
        }
        saved = client.table("doctor_assignments").insert(assignment).execute()
        return jsonify({
            "message": "Doctor assignment request created. Doctor confirmation is still required.",
            "assignment": (saved.data or [assignment])[0],
        }), 201
    except Exception as exc:
        print("DOCTOR ASSIGNMENT ERROR:", repr(exc))
        error_text = str(exc).lower()
        if "assessment_sessions" in error_text and ("does not exist" in error_text or "schema cache" in error_text):
            return jsonify({
                "error": "Assessment-session database migration is not applied. Apply 20261218_create_assessment_sessions.sql first."
            }), 503
        if "duplicate key value violates unique constraint" in error_text:
            return jsonify({
                "error": "A duplicate assignment record already exists. Refresh the patient visit and try again."
            }), 409
        return jsonify({"error": "Unable to create doctor assignment request"}), 500


@doctor_routing_bp.patch("/api/doctor/assignments/<assignment_id>/respond")
def respond_to_assignment(assignment_id):
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "doctor":
        return jsonify({"error": "Only doctors can respond to assignment requests"}), 403
    assignment_id = _uuid(assignment_id)
    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400
    data = request.get_json(silent=True) or {}
    decision = str(data.get("decision") or "").upper()
    if decision not in {"ACCEPTED", "DECLINED"}:
        return jsonify({"error": "decision must be ACCEPTED or DECLINED"}), 400
    note = data.get("note")
    if note is not None and not isinstance(note, str):
        return jsonify({"error": "note must be text"}), 400

    try:
        if decision == "ACCEPTED":
            availability_result = (
                client.table("doctor_availability")
                .select("availability_status")
                .eq("doctor_user_id", str(user.id))
                .maybe_single()
                .execute()
            )
            if availability_label(availability_result.data) != "AVAILABLE":
                return jsonify({"error": "Your current availability is not AVAILABLE. Update status before accepting."}), 409
            schedules = (
                client.table("doctor_schedules")
                .select("doctor_user_id, day_of_week, start_time, end_time, timezone, is_active")
                .eq("doctor_user_id", str(user.id))
                .eq("is_active", True)
                .execute().data or []
            )
            if not any(schedule_is_active(row, datetime.now(timezone.utc)) for row in schedules):
                return jsonify({"error": "No active duty schedule covers the current time."}), 409

        result = (
            client.table("doctor_assignments")
            .update({
                "assignment_status": decision,
                "doctor_response_at": datetime.now(timezone.utc).isoformat(),
                "doctor_response_note": note,
            })
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .eq("assignment_status", "REQUESTED")
            .execute()
        )
        if not result.data:
            return jsonify({"error": "Pending assignment request not found"}), 404
        return jsonify({"message": f"Assignment {decision.lower()}", "assignment": result.data}), 200
    except Exception as exc:
        print("DOCTOR ASSIGNMENT RESPONSE ERROR:", repr(exc))
        return jsonify({"error": "Unable to update assignment response"}), 500


@doctor_routing_bp.patch("/api/doctor/assignments/<assignment_id>/complete")
def complete_doctor_assignment(assignment_id):
    """Let the assigned doctor close an accepted operational assignment."""
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "doctor":
        return jsonify({"error": "Only doctors can complete their assignments"}), 403

    assignment_id = _uuid(assignment_id)
    if not assignment_id:
        return jsonify({"error": "Invalid assignment ID"}), 400

    try:
        result = (
            client.table("doctor_assignments")
            .update({
                "assignment_status": "COMPLETED",
                "doctor_response_at": datetime.now(timezone.utc).isoformat(),
            })
            .eq("id", assignment_id)
            .eq("doctor_user_id", str(user.id))
            .eq("assignment_status", "ACCEPTED")
            .execute()
        )
        if not result.data:
            return jsonify({"error": "Accepted assignment was not found"}), 404
        return jsonify({"message": "Assignment marked completed", "assignment": result.data}), 200
    except Exception as exc:
        print("COMPLETE DOCTOR ASSIGNMENT ERROR:", repr(exc))
        return jsonify({"error": "Unable to complete doctor assignment"}), 500


@doctor_routing_bp.get("/api/doctor/assignments/me")
def my_assignment_requests():
    user, role, client, failure = _context()
    if failure:
        return failure
    if role != "doctor":
        return jsonify({"error": "Only doctors can view their assignment requests"}), 403
    try:
        result = (
            client.table("doctor_assignments")
            .select("id, patient_id, visit_id, assessment_id, speciality, department, presentation_key, routing_reason, assignment_status, created_at")
            .eq("doctor_user_id", str(user.id))
            .order("created_at", desc=True)
            .limit(100)
            .execute()
        )
        records = result.data or []
        patient_ids = sorted({str(row["patient_id"]) for row in records if row.get("patient_id")})
        patient_map = {}
        if patient_ids:
            patient_result = (
                client.table("patients")
                .select("id, patient_code, first_name, last_name")
                .in_("id", patient_ids)
                .execute()
            )
            patient_map = {str(row["id"]): row for row in (patient_result.data or [])}
        visit_ids = sorted({str(row["visit_id"]) for row in records if row.get("visit_id")})
        visit_map = {}
        if visit_ids:
            visit_result = (
                client.table("visits")
                .select("id, patient_id, chief_complaint, visit_type, created_at")
                .in_("id", visit_ids)
                .execute()
            )
            visit_map = {str(row["id"]): row for row in (visit_result.data or [])}

        for record in records:
            record["patient"] = patient_map.get(str(record.get("patient_id")), {})
            visit_summary = visit_map.get(str(record.get("visit_id")), {})
            # Expose only basic referral context while status is REQUESTED.
            if str(visit_summary.get("patient_id")) == str(record.get("patient_id")):
                record["visit"] = visit_summary
            else:
                record["visit"] = {}

        # Dashboard urgency counts come ONLY from saved triage_assessments.
        # Model disease candidates and model scores are deliberately excluded.
        visit_pairs = {
            (str(row.get("patient_id")), str(row.get("visit_id")))
            for row in records
            if row.get("patient_id") and row.get("visit_id")
        }
        assigned_assessment_ids = sorted({
            str(row["assessment_id"])
            for row in records
            if row.get("assessment_id")
        })
        emergency_assessment_ids = set()
        if assigned_assessment_ids:
            saved_assessments = (
                client.table("triage_assessments")
                .select("*")
                .in_("id", assigned_assessment_ids)
                .execute()
                .data
                or []
            )
            for saved in saved_assessments:
                if not is_approved_final_classification(saved):
                    continue
                pair = (str(saved.get("patient_id")), str(saved.get("visit_id")))
                urgency = str(saved.get("urgency_level") or "")
                if pair in visit_pairs and urgency.casefold() == "emergency":
                    emergency_assessment_ids.add(str(saved.get("id")))

        dashboard_counts = {
            "distinct_mapped_patients": len(patient_ids),
            "requested_assignments": sum(
                1 for row in records if row.get("assignment_status") == "REQUESTED"
            ),
            "accepted_assignments": sum(
                1 for row in records if row.get("assignment_status") == "ACCEPTED"
            ),
            "saved_emergency_cases": len(emergency_assessment_ids),
        }
        return jsonify({
            "assignments": records,
            "dashboard_counts": dashboard_counts,
        }), 200
    except Exception as exc:
        print("GET DOCTOR ASSIGNMENT REQUESTS ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve assignment requests"}), 500


