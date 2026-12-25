"""Academic-only doctor routing for IntelliTriage test accounts.

This module is deliberately separate from clinically approved routing.
Mappings created here are demonstration configuration, not clinical guidance.
"""
from datetime import datetime, timezone
import json
import re
import traceback
from uuid import UUID

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user
from services.doctor_availability_service import availability_label, schedule_is_active
from services.sparse_symptom_prediction_service import get_supported_disease_labels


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


def _admin_context():
    user, error = verify_user()
    if error:
        return None, None, (jsonify({"error": error}), 401)
    try:
        admin = get_admin_client()
        roles = (
            admin.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
            .data
            or []
        )
        if not roles or str(roles[0].get("role") or "").lower() != "admin":
            return None, None, (jsonify({"error": "Administrator access required"}), 403)
        return user, admin, None
    except Exception as exc:
        print("ACADEMIC DEMO MAPPING ADMIN AUTH ERROR:", repr(exc))
        traceback.print_exc()
        return None, None, (jsonify({"error": "Unable to verify administrator permissions"}), 500)


def _admin_demo_mapping_payload(admin):
    labels = get_supported_disease_labels()
    if not labels:
        raise RuntimeError("The active SymbiPredict model returned no disease labels.")
    keys = [_key(label) for label in labels]
    # The active model artifact is the source of truth for labels. Database
    # catalogue metadata is optional and must not hide model-supported labels.
    mapping_rows = (
        admin.table("demo_specialty_routes")
        .select("id, presentation_key, display_name, department, speciality, is_active, created_at, updated_at")
        .in_("presentation_key", keys)
        .order("display_name")
        .execute()
        .data
        or []
    )
    mappings_by_key = {}
    for row in mapping_rows:
        mappings_by_key.setdefault(_key(row.get("presentation_key")), []).append(row)

    doctors = (
        admin.table("staff_profiles")
        .select("user_id, full_name, staff_code, specialization, role, approval_status")
        .eq("role", "doctor")
        .eq("approval_status", "approved")
        .execute()
        .data
        or []
    )
    doctor_ids = [str(row["user_id"]) for row in doctors if row.get("user_id")]
    additional_cases = []
    if doctor_ids:
        additional_cases = (
            admin.table("demo_doctor_additional_cases")
            .select("id, doctor_user_id, case_label, normalized_case_key")
            .in_("doctor_user_id", doctor_ids)
            .order("case_label")
            .execute()
            .data
            or []
        )
    cases_by_doctor = {}
    for item in additional_cases:
        cases_by_doctor.setdefault(str(item.get("doctor_user_id")), []).append(item)
    for doctor in doctors:
        doctor["additional_demo_cases"] = cases_by_doctor.get(str(doctor.get("user_id")), [])
    specialties = sorted({
        str(row.get("specialization") or "").strip()
        for row in doctors
        if str(row.get("specialization") or "").strip()
    }, key=str.casefold)
    doctors_by_speciality = _active_doctors_by_speciality(admin, specialties)
    for doctors_for_specialty in doctors_by_speciality.values():
        for doctor in doctors_for_specialty:
            doctor["additional_demo_cases"] = cases_by_doctor.get(str(doctor.get("user_id")), [])
    departments = sorted({
        str(row.get("department") or "").strip()
        for row in mapping_rows
        if str(row.get("department") or "").strip()
    }, key=str.casefold)

    conditions = []
    for label in labels:
        key = _key(label)
        mappings = mappings_by_key.get(key, [])
        active = any(bool(row.get("is_active")) for row in mappings)
        condition_mappings = []
        for mapping in mappings:
            matched = doctors_by_speciality.get(
                str(mapping.get("speciality") or "").strip().casefold(), []
            )
            condition_mappings.append({
                **mapping,
                "matching_doctors": [
                    {
                        "full_name": doctor.get("full_name"),
                        "staff_code": doctor.get("staff_code"),
                        "specialization": doctor.get("specialization"),
                        "availability_status": doctor.get("availability_status"),
                        "schedule_active_now": doctor.get("schedule_active_now", False),
                        "demo_routing_status": doctor.get("demo_routing_status"),
                        "additional_demo_cases": doctor.get("additional_demo_cases", []),
                    }
                    for doctor in matched
                ],
                "eligible_doctor_count": sum(
                    1 for doctor in matched
                    if doctor.get("demo_routing_status") == "AVAILABLE_NOW"
                ),
            })
        conditions.append({
            "presentation_key": key,
            "display_name": label,
            "source_label": label,
            "is_supported_by_model": True,
            "mapping_status": "ACTIVE" if active else "INACTIVE" if mappings else "NOT_CONFIGURED",
            "mappings": condition_mappings,
        })

    return {
        "conditions": conditions,
        "specialties": specialties,
        "departments": departments,
        "total_model_conditions": len(conditions),
        "conditions_with_active_mappings": sum(1 for row in conditions if row["mapping_status"] == "ACTIVE"),
        "doctors": doctors,
        "custom_demo_labels": (
            admin.table("custom_demo_disease_labels")
            .select("id, label, normalized_label, created_at")
            .order("label")
            .execute()
            .data
            or []
        ),
        "notice": DEMO_NOTICE,
        "mode": "ACADEMIC_DEMO_ONLY",
        "clinical_approval_created": False,
    }


@demo_routing_bp.post("/api/admin/demo-doctors/<doctor_user_id>/additional-cases")
def admin_add_demo_doctor_case(doctor_user_id):
    _user, admin, failure = _admin_context()
    if failure:
        return failure
    doctor_user_id = _uuid(doctor_user_id)
    if not doctor_user_id:
        return jsonify({"error": "Invalid doctor account ID"}), 400
    data = request.get_json(silent=True)
    label = data.get("case_label") if isinstance(data, dict) else None
    normalized = _key(label)
    if not normalized or len(str(label).strip()) > 120:
        return jsonify({"error": "case_label must contain 1 to 120 characters"}), 400
    if data.get("academic_demo_confirmation") is not True:
        return jsonify({"error": "Explicit academic demo capability confirmation is required"}), 400
    doctor_rows = (
        admin.table("staff_profiles")
        .select("user_id")
        .eq("user_id", doctor_user_id)
        .eq("role", "doctor")
        .eq("approval_status", "approved")
        .limit(1)
        .execute()
        .data or []
    )
    if not doctor_rows:
        return jsonify({"error": "An approved doctor profile is required"}), 404
    existing = (admin.table("demo_doctor_additional_cases")
        .select("id")
        .eq("doctor_user_id", doctor_user_id)
        .eq("normalized_case_key", normalized)
        .limit(1)
        .execute().data or [])
    if existing:
        return jsonify({"error": "This doctor already has that additional demo case"}), 409
    record = {"doctor_user_id": doctor_user_id, "case_label": str(label).strip(), "normalized_case_key": normalized}
    try:
        rows = admin.table("demo_doctor_additional_cases").insert(record).execute().data or []
        if not rows:
            raise RuntimeError("No additional demo case was returned after insert")
        return jsonify({"case": rows[0], "message": "Academic demo capability saved; no clinical competency was asserted"}), 201
    except Exception as exc:
        if "duplicate key" in str(exc).casefold() or "unique constraint" in str(exc).casefold():
            return jsonify({"error": "This doctor already has that additional demo case"}), 409
        print("ADD DEMO DOCTOR CASE ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to save additional academic demo case"}), 500


@demo_routing_bp.delete("/api/admin/demo-doctor-additional-cases/<case_id>")
def admin_delete_demo_doctor_case(case_id):
    _user, admin, failure = _admin_context()
    if failure:
        return failure
    case_id = _uuid(case_id)
    if not case_id:
        return jsonify({"error": "Invalid additional case ID"}), 400
    rows = admin.table("demo_doctor_additional_cases").delete().eq("id", case_id).execute().data or []
    if not rows:
        return jsonify({"error": "Additional academic demo case not found"}), 404
    return jsonify({"message": "Additional academic demo case removed"}), 200


@demo_routing_bp.post("/api/admin/custom-demo-disease-labels")
def admin_create_custom_demo_label():
    user, admin, failure = _admin_context()
    if failure:
        return failure
    data = request.get_json(silent=True)
    label = data.get("label") if isinstance(data, dict) else None
    normalized = _key(label)
    if not normalized or len(str(label).strip()) > 120:
        return jsonify({"error": "label must contain 1 to 120 characters"}), 400
    if not isinstance(data, dict) or data.get("academic_demo_confirmation") is not True:
        return jsonify({"error": "Explicit supervisor/team academic demo confirmation is required"}), 400
    if normalized in {_key(value) for value in get_supported_disease_labels()}:
        return jsonify({"error": "This label is already supported by the active ML model"}), 409
    existing = (admin.table("custom_demo_disease_labels")
        .select("id")
        .eq("normalized_label", normalized)
        .limit(1)
        .execute().data or [])
    if existing:
        return jsonify({"error": "A custom academic demo label with the same normalized name already exists"}), 409
    record = {"label": str(label).strip(), "normalized_label": normalized, "created_by": str(user.id)}
    try:
        rows = admin.table("custom_demo_disease_labels").insert(record).execute().data or []
        if not rows:
            raise RuntimeError("No custom academic demo label was returned after insert")
        return jsonify({"label": rows[0], "message": "Manual academic demo label saved separately from ML model classes"}), 201
    except Exception as exc:
        if "duplicate key" in str(exc).casefold() or "unique constraint" in str(exc).casefold():
            return jsonify({"error": "A custom academic demo label with the same normalized name already exists"}), 409
        print("CREATE CUSTOM DEMO LABEL ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to save custom academic demo label"}), 500


@demo_routing_bp.delete("/api/admin/custom-demo-disease-labels/<label_id>")
def admin_delete_custom_demo_label(label_id):
    _user, admin, failure = _admin_context()
    if failure:
        return failure
    label_id = _uuid(label_id)
    if not label_id:
        return jsonify({"error": "Invalid custom label ID"}), 400
    rows = admin.table("custom_demo_disease_labels").delete().eq("id", label_id).execute().data or []
    if not rows:
        return jsonify({"error": "Custom academic demo label not found"}), 404
    return jsonify({"message": "Custom academic demo label removed"}), 200


@demo_routing_bp.get("/api/admin/demo-specialty-routes")
def admin_list_demo_specialty_routes():
    user, admin, failure = _admin_context()
    if failure:
        return failure
    try:
        return jsonify(_admin_demo_mapping_payload(admin)), 200
    except Exception as exc:
        print("LIST ACADEMIC DEMO MAPPINGS ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({
            "error": "Unable to load the active model labels and academic demo mappings",
            "details": str(exc)[:500],
        }), 500


@demo_routing_bp.post("/api/admin/demo-specialty-routes")
def admin_create_demo_specialty_route():
    user, admin, failure = _admin_context()
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    labels = get_supported_disease_labels()
    label_by_key = {_key(label): label for label in labels}
    key = _key(data.get("presentation_key"))
    if not key or key not in label_by_key:
        return jsonify({"error": "Select a disease label supported by the active model"}), 400
    department = data.get("department")
    if not isinstance(department, str) or not department.strip() or len(department.strip()) > 120:
        return jsonify({"error": "department must contain 1 to 120 characters"}), 400
    speciality = data.get("speciality")
    if not isinstance(speciality, str) or not speciality.strip() or len(speciality.strip()) > 120:
        return jsonify({"error": "speciality must contain 1 to 120 characters"}), 400
    if data.get("academic_demo_confirmation") is not True:
        return jsonify({"error": "Explicit academic demonstration confirmation is required"}), 400
    specialty_rows = (
        admin.table("staff_profiles")
        .select("specialization")
        .eq("role", "doctor")
        .eq("approval_status", "approved")
        .execute()
        .data
        or []
    )
    available_specialties = {
        str(row.get("specialization") or "").strip().casefold(): str(row.get("specialization") or "").strip()
        for row in specialty_rows
        if str(row.get("specialization") or "").strip()
    }
    normalized_speciality = available_specialties.get(speciality.strip().casefold())
    if not normalized_speciality:
        return jsonify({"error": "Choose a specialty from an existing approved doctor profile"}), 400
    department = department.strip()
    duplicates = (
        admin.table("demo_specialty_routes")
        .select("id, is_active")
        .eq("presentation_key", key)
        .eq("department", department)
        .eq("speciality", normalized_speciality)
        .limit(1)
        .execute()
        .data
        or []
    )
    if duplicates:
        return jsonify({"error": "This exact academic demo mapping already exists; edit or reactivate the existing row."}), 409
    record = {
        "presentation_key": key,
        "display_name": label_by_key[key],
        "department": department,
        "speciality": normalized_speciality,
        "created_by": str(user.id),
        "is_active": True,
    }
    try:
        rows = admin.table("demo_specialty_routes").insert(record).execute().data or []
        if not rows:
            raise RuntimeError("No academic demo route was returned after insert")
        return jsonify({"message": "Academic demo mapping saved; no clinical approval was created", "mapping": rows[0], "mode": "ACADEMIC_DEMO_ONLY", "notice": DEMO_NOTICE}), 201
    except Exception as exc:
        message = str(exc).casefold()
        if "duplicate key" in message or "unique constraint" in message:
            return jsonify({"error": "This exact academic demo mapping already exists"}), 409
        print("CREATE ADMIN ACADEMIC DEMO MAPPING ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to save academic demo mapping"}), 500


@demo_routing_bp.patch("/api/admin/demo-specialty-routes/<mapping_id>")
def admin_update_demo_specialty_route(mapping_id):
    user, admin, failure = _admin_context()
    if failure:
        return failure
    mapping_id = _uuid(mapping_id)
    if not mapping_id:
        return jsonify({"error": "Invalid mapping ID"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    current_rows = (
        admin.table("demo_specialty_routes")
        .select("id, presentation_key, department, speciality, is_active")
        .eq("id", mapping_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not current_rows:
        return jsonify({"error": "Academic demo mapping not found"}), 404
    current = current_rows[0]
    changes = {}
    for field in ("department", "speciality"):
        if field in data:
            value = data[field]
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 120:
                return jsonify({"error": f"{field} must contain 1 to 120 characters"}), 400
            changes[field] = value.strip()
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({"error": "is_active must be true or false"}), 400
        changes["is_active"] = data["is_active"]
    if not changes:
        return jsonify({"error": "Provide department, speciality, or is_active to update"}), 400
    if data.get("academic_demo_confirmation") is not True:
        return jsonify({"error": "Explicit academic demonstration confirmation is required"}), 400
    speciality = changes.get("speciality", current.get("speciality"))
    department = changes.get("department", current.get("department"))
    specialty_rows = (
        admin.table("staff_profiles")
        .select("specialization")
        .eq("role", "doctor")
        .eq("approval_status", "approved")
        .execute()
        .data
        or []
    )
    available_specialties = {
        str(row.get("specialization") or "").strip().casefold(): str(row.get("specialization") or "").strip()
        for row in specialty_rows
        if str(row.get("specialization") or "").strip()
    }
    normalized_speciality = available_specialties.get(str(speciality or "").strip().casefold())
    if not normalized_speciality:
        return jsonify({"error": "Choose a specialty from an existing approved doctor profile"}), 400
    changes["speciality"] = normalized_speciality
    duplicates = (
        admin.table("demo_specialty_routes")
        .select("id")
        .eq("presentation_key", current["presentation_key"])
        .eq("department", department)
        .eq("speciality", normalized_speciality)
        .execute()
        .data
        or []
    )
    if any(str(row.get("id")) != mapping_id for row in duplicates):
        return jsonify({"error": "This exact academic demo mapping already exists"}), 409
    changes["updated_at"] = datetime.now(timezone.utc).isoformat()
    rows = (
        admin.table("demo_specialty_routes")
        .update(changes)
        .eq("id", mapping_id)
        .execute()
        .data
        or []
    )
    if not rows:
        return jsonify({"error": "Academic demo mapping was not updated"}), 409
    return jsonify({"message": "Academic demo mapping updated; clinical approval status was not changed", "mapping": rows[0], "notice": DEMO_NOTICE}), 200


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
    if doctor_ids:
        doctor_role_rows = (
            admin.table("user_roles")
            .select("user_id")
            .in_("user_id", doctor_ids)
            .eq("role", "doctor")
            .execute()
            .data or []
        )
        doctor_role_ids = {str(row.get("user_id")) for row in doctor_role_rows if row.get("user_id")}
        doctors = [row for row in doctors if str(row.get("user_id")) in doctor_role_ids]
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
        schedules = schedules_by_id.get(doctor_id, [])
        active_shift = any(schedule_is_active(item, now) for item in schedules)
        item = {
            **doctor,
            "availability_status": status,
            "expected_available_at": (availability or {}).get("expected_available_at"),
            "schedule_active_now": active_shift,
            "active_schedule_count": len(schedules),
            "demo_routing_status": "AVAILABLE_NOW" if status == "AVAILABLE" and active_shift else "NOT_AVAILABLE_NOW",
        }
        grouped.setdefault(str(doctor.get("specialization") or "").strip().casefold(), []).append(item)

    for key in grouped:
        grouped[key].sort(key=lambda item: str(item.get("full_name") or "").casefold())
    return grouped


@demo_routing_bp.get("/api/nurse/demo-routing/mapped-doctors")
def nurse_demo_mapped_doctors():
    """List active academic mappings with mapped doctors and live eligibility."""
    _user, _role, _profile, admin, failure = _staff_context({"nurse"})
    if failure:
        return failure
    try:
        mappings = (
            admin.table("demo_specialty_routes")
            .select("id, presentation_key, display_name, department, speciality, doctor_user_id, is_active")
            .eq("is_active", True)
            .order("department")
            .order("display_name")
            .execute()
            .data or []
        )
        if not mappings:
            return jsonify({
                "directory_status": "NO_ACTIVE_MAPPINGS",
                "active_mapping_count": 0,
                "doctors": [],
                "unmatched_mappings": [],
                "notice": DEMO_NOTICE,
            }), 200

        specialties = list({str(row.get("speciality") or "").strip() for row in mappings if row.get("speciality")})
        doctors_by_specialty = _active_doctors_by_speciality(admin, specialties)
        grouped_doctors = {}
        unmatched_mappings = []
        for mapping in mappings:
            specialty = str(mapping.get("speciality") or "").strip()
            candidates = doctors_by_specialty.get(specialty.casefold(), [])
            doctor_user_id = mapping.get("doctor_user_id")
            if doctor_user_id:
                candidates = [doctor for doctor in candidates if str(doctor.get("user_id")) == str(doctor_user_id)]
            if not candidates:
                unmatched_mappings.append({
                    **mapping,
                    "status": "NO_APPROVED_MATCHING_DOCTOR",
                    "status_message": "This active academic mapping has no matching approved doctor profile.",
                })
                continue
            for doctor in candidates:
                doctor_id = str(doctor["user_id"])
                item = grouped_doctors.setdefault(doctor_id, {
                    **doctor,
                    "approval_status": "approved",
                    "eligibility_status": (
                        "MAPPED_AND_ELIGIBLE"
                        if doctor.get("demo_routing_status") == "AVAILABLE_NOW"
                        else "MAPPED_BUT_UNAVAILABLE"
                    ),
                    "mapped_departments": [],
                    "mapped_diseases": [],
                    "mappings": [],
                })
                mapping_detail = {
                    "id": mapping.get("id"),
                    "presentation_key": mapping.get("presentation_key"),
                    "disease_name": mapping.get("display_name"),
                    "department": mapping.get("department"),
                    "speciality": specialty,
                    "legacy_specialty_mapping": not bool(doctor_user_id),
                }
                item["mappings"].append(mapping_detail)
                department_name = str(mapping.get("department") or "").strip()
                if department_name and department_name not in item["mapped_departments"]:
                    item["mapped_departments"].append(department_name)
                disease_name = str(mapping.get("display_name") or mapping.get("presentation_key") or "").strip()
                if disease_name and disease_name not in item["mapped_diseases"]:
                    item["mapped_diseases"].append(disease_name)

        doctors = sorted(grouped_doctors.values(), key=lambda item: str(item.get("full_name") or "").casefold())
        return jsonify({
            "directory_status": "ACTIVE_MAPPINGS",
            "active_mapping_count": len(mappings),
            "mapped_doctor_count": len(doctors),
            "doctors": doctors,
            "unmatched_mappings": unmatched_mappings,
            "notice": DEMO_NOTICE,
        }), 200
    except Exception as exc:
        print("NURSE ACADEMIC MAPPED DOCTORS ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve academic demo mapped doctors"}), 500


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
            .select("id, presentation_key, display_name, department, speciality, doctor_user_id, is_active")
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
                candidate_results.append({
                    **candidate,
                    "mapping_status": "AWAITING_DEMO_MAPPING",
                    "recommendation_status": "MAPPING_NOT_CONFIGURED",
                    "status_message": "No academic demo doctor mapping is configured for this disease.",
                })
                continue
            candidate_results.append({
                **candidate,
                "mapping_status": "DEMO_CONFIGURED",
                "recommendation_status": "CHECKING_ELIGIBILITY",
            })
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
                    "doctor_user_ids": [],
                    "legacy_specialty_mapping": False,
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
                if mapping.get("doctor_user_id"):
                    if str(mapping["doctor_user_id"]) not in group["doctor_user_ids"]:
                        group["doctor_user_ids"].append(str(mapping["doctor_user_id"]))
                else:
                    group["legacy_specialty_mapping"] = True

        groups = list(group_store.values())
        doctor_groups = _active_doctors_by_speciality(admin, [item["speciality"] for item in groups])
        now = datetime.now(timezone.utc).isoformat()
        for group in groups:
            doctors = doctor_groups.get(group["speciality"].casefold(), [])
            if not group["legacy_specialty_mapping"]:
                doctor_ids = set(group["doctor_user_ids"])
                doctors = [item for item in doctors if str(item.get("user_id")) in doctor_ids]
            group["available_doctors"] = [item for item in doctors if item["demo_routing_status"] == "AVAILABLE_NOW"]
            group["other_doctors"] = [item for item in doctors if item["demo_routing_status"] != "AVAILABLE_NOW"]
            group["recommendation_status"] = "MATCHED" if group["available_doctors"] else "NO_CURRENTLY_AVAILABLE_DOCTOR"
            group["recommendation_message"] = (
                "Eligible academic demonstration doctors are available."
                if group["available_doctors"]
                else "No matching doctor is currently available."
            )
            group["requires_nurse_confirmation"] = True

        for result in candidate_results:
            if result["mapping_status"] != "DEMO_CONFIGURED":
                continue
            matched_groups = [group for group in groups if result["presentation_key"] in group["candidate_keys"]]
            eligible = any(group["available_doctors"] for group in matched_groups)
            result["recommendation_status"] = "MATCHED" if eligible else "NO_ELIGIBLE_DOCTOR"
            result["status_message"] = (
                "Eligible academic demonstration doctors are available."
                if eligible
                else "No matching doctor is currently available."
            )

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
    raw_session_id = data.get("assessment_session_id")
    assessment_session_id = _uuid(raw_session_id) if raw_session_id else None
    speciality = data.get("speciality")
    department = data.get("department")
    raw_keys = data.get("presentation_keys")
    if raw_keys is None:
        raw_keys = [data.get("presentation_key")]
    if not patient_id or not visit_id or not doctor_user_id:
        return jsonify({"error": "Valid patient_id, visit_id and doctor_user_id are required"}), 400
    if data.get("assessment_id") and not assessment_id:
        return jsonify({"error": "Invalid assessment_id"}), 400
    if raw_session_id and not assessment_session_id:
        return jsonify({"error": "Invalid assessment_session_id"}), 400
    if not assessment_session_id:
        return jsonify({"error": "An assessment_session_id is required to create a session-scoped assignment"}), 400
    if assessment_id and assessment_session_id and assessment_id != assessment_session_id:
        return jsonify({"error": "assessment_id and assessment_session_id must identify the same assessment"}), 400
    assessment_session_id = assessment_session_id or assessment_id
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
            .select("presentation_key, doctor_user_id, department, speciality, is_active")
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
            and (not row.get("doctor_user_id") or str(row.get("doctor_user_id")) == doctor_user_id)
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

        if assessment_session_id:
            session = (
                admin.table("assessment_sessions")
                .select("id, patient_id, visit_id, session_status")
                .eq("id", assessment_session_id)
                .maybe_single()
                .execute()
                .data
            )
            if session:
                if str(session.get("patient_id")) != patient_id or str(session.get("visit_id")) != visit_id:
                    return jsonify({"error": "Assessment session does not belong to the selected patient visit"}), 400
                if session.get("session_status") != "OPEN":
                    return jsonify({"error": "This assessment session is closed"}), 409
                assessment_id = assessment_id or assessment_session_id
            elif assessment_id:
                # Backward compatibility for a saved legacy triage assessment.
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
            else:
                return jsonify({"error": "Assessment session was not found"}), 400

        saved_predictions = (
            admin.table("disease_prediction_demo_results")
            .select("id, prediction_output, assessment_session_id")
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .eq("assessment_session_id", assessment_session_id) if assessment_session_id else
            admin.table("disease_prediction_demo_results")
            .select("id, prediction_output, assessment_session_id")
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
        )
        saved_predictions = (
            saved_predictions
            .order("created_at", desc=True)
            .limit(1)
            .execute()
            .data or []
        )
        if not saved_predictions:
            return jsonify({"error": "Generate and save the research-only prediction for this visit before requesting a demonstration assignment"}), 409
        prediction = saved_predictions[0]
        prediction_output = prediction.get("prediction_output")
        if isinstance(prediction_output, str):
            try:
                prediction_output = json.loads(prediction_output)
            except (TypeError, ValueError):
                prediction_output = []
        saved_keys = {
            _key(item.get("condition"))
            for item in (prediction_output if isinstance(prediction_output, list) else [])
            if isinstance(item, dict) and item.get("condition")
        }
        missing_prediction_keys = [key for key in keys if key not in saved_keys]
        if missing_prediction_keys:
            return jsonify({
                "error": "Assignment candidates must come from the saved prediction for this assessment.",
                "unverified_presentation_keys": missing_prediction_keys,
            }), 409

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
            "assessment_session_id": assessment_session_id,
            "prediction_result_id": prediction.get("id"),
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


@demo_routing_bp.get("/api/nurse/demo-routing/assignments")
def list_nurse_demo_assignments():
    user, role, profile, admin, failure = _staff_context({"nurse"})
    if failure:
        return failure

    patient_id = _uuid(request.args.get("patient_id"))
    visit_id = _uuid(request.args.get("visit_id"))
    if not patient_id or not visit_id:
        return jsonify({"error": "Valid patient_id and visit_id are required"}), 400

    try:
        query = (
            admin.table("doctor_assignments")
            .select(
                "id, patient_id, visit_id, assessment_id, assessment_session_id, "
                "prediction_result_id, doctor_user_id, presentation_key, speciality, "
                "department, assignment_status, created_at"
            )
            .eq("assigned_by", str(user.id))
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
        )
        session_id = _uuid(request.args.get("assessment_session_id"))
        if request.args.get("assessment_session_id") and not session_id:
            return jsonify({"error": "Invalid assessment_session_id"}), 400
        if session_id:
            query = query.eq("assessment_session_id", session_id)
        rows = query.order("created_at", desc=True).limit(50).execute().data or []
        return jsonify({
            "assignments": rows,
            "routing_mode": "ACADEMIC_DEMO_ONLY",
            "notice": DEMO_NOTICE,
        }), 200
    except Exception as exc:
        print("LIST NURSE DEMO ASSIGNMENTS ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve academic demonstration assignments"}), 500
