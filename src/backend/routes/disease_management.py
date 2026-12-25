"""Doctor-submitted academic diseases and administrator demo mappings."""
from datetime import datetime, timezone
import re
import traceback
from uuid import UUID

from flask import Blueprint, jsonify, request

from routes.demo_routing import _active_doctors_by_speciality, _admin_context, _key, _staff_context, DEMO_NOTICE
from services.sparse_symptom_prediction_service import get_supported_disease_labels


disease_management_bp = Blueprint("academic_disease_management", __name__)


def _uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _symptom_key(value):
    return re.sub(r"[^a-z0-9]+", "_", value.strip().casefold()).strip("_")


def _is_missing_optional_schema_object(exc):
    """Recognize PostgREST/Postgres missing-table or missing-column errors."""
    code = str(getattr(exc, "code", "") or "")
    message = str(exc).casefold()
    return code in {"PGRST204", "PGRST205", "42P01", "42703"} or any(
        marker in message for marker in ("schema cache", "does not exist", "could not find the table")
    )


def _attach_symptoms(admin, records):
    ids = [str(row["id"]) for row in records if row.get("id")]
    by_disease = {item: [] for item in ids}
    if ids:
        rows = (admin.table("doctor_submitted_disease_symptoms")
            .select("id, disease_id, symptom_name, normalized_symptom_key, created_at")
            .in_("disease_id", ids)
            .order("symptom_name")
            .execute().data or [])
        for row in rows:
            by_disease.setdefault(str(row.get("disease_id")), []).append(row)
    return [{**row, "symptoms": by_disease.get(str(row.get("id")), [])} for row in records]


def _approved_academic_doctors(admin):
    """Return approved doctor profiles whose auth role also says doctor."""
    profiles = (admin.table("staff_profiles")
        .select("user_id, full_name, staff_code, specialization, role, approval_status")
        .eq("role", "doctor")
        .eq("approval_status", "approved")
        .execute().data or [])
    ids = [str(row["user_id"]) for row in profiles if row.get("user_id")]
    if not ids:
        return []
    role_rows = (admin.table("user_roles")
        .select("user_id")
        .in_("user_id", ids)
        .eq("role", "doctor")
        .execute().data or [])
    valid_ids = {str(row.get("user_id")) for row in role_rows if row.get("user_id")}
    return [row for row in profiles if str(row.get("user_id")) in valid_ids]


def _known_academic_departments(admin, approved_doctors=None):
    """Use registered doctor specialties plus stored mapping labels.

    staff_profiles has no separate department column. A specialty is therefore
    the department label for new academic mappings; existing mapping labels are
    retained so admins can still edit the legacy Pulmonology (Demo) row.
    """
    route_rows = admin.table("demo_specialty_routes").select("department").execute().data or []
    profiles = approved_doctors if approved_doctors is not None else _approved_academic_doctors(admin)
    names = [row.get("department") for row in route_rows]
    names.extend(row.get("specialization") for row in profiles)
    return sorted({str(value).strip() for value in names if value and str(value).strip()}, key=str.casefold)


@disease_management_bp.get("/api/doctor/disease-submissions")
def doctor_list_disease_submissions():
    user, _role, _profile, admin, failure = _staff_context({"doctor"})
    if failure:
        return failure
    try:
        rows = (admin.table("doctor_submitted_diseases")
            .select("id, disease_name, description, source_type, review_status, department_requested, created_by, reviewed_by, reviewed_at, created_at, updated_at")
            .eq("created_by", str(user.id))
            .order("created_at", desc=True)
            .execute().data or [])
        department_rows = (admin.table("demo_specialty_routes")
            .select("department")
            .execute().data or [])
        departments = sorted({str(row.get("department") or "").strip() for row in department_rows if row.get("department")}, key=str.casefold)
        return jsonify({"submissions": _attach_symptoms(admin, rows), "department_options": departments}), 200
    except Exception as exc:
        print("DOCTOR DISEASE SUBMISSION LIST ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve your disease submissions"}), 500


@disease_management_bp.post("/api/doctor/disease-submissions")
def doctor_submit_disease():
    user, _role, _profile, admin, failure = _staff_context({"doctor"})
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    name = data.get("disease_name")
    description = data.get("description", "")
    department = data.get("department_requested")
    symptoms = data.get("symptoms")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 160:
        return jsonify({"error": "Disease name must contain 1 to 160 characters"}), 400
    if not isinstance(description, str) or len(description.strip()) > 1000:
        return jsonify({"error": "Description must be 1000 characters or fewer"}), 400
    if not isinstance(department, str) or not department.strip() or len(department.strip()) > 120:
        return jsonify({"error": "A requested department must contain 1 to 120 characters"}), 400
    if not isinstance(symptoms, list) or not 1 <= len(symptoms) <= 30:
        return jsonify({"error": "Provide between 1 and 30 symptoms"}), 400
    normalized_name = _key(name)
    model_keys = {_key(item) for item in get_supported_disease_labels()}
    if normalized_name in model_keys:
        return jsonify({"error": "This disease is already in the SymbiPredict model catalogue"}), 409
    cleaned_symptoms = []
    seen = set()
    for item in symptoms:
        if not isinstance(item, str) or not item.strip() or len(item.strip()) > 120:
            return jsonify({"error": "Each symptom must contain 1 to 120 characters"}), 400
        key = _symptom_key(item)
        if key in seen:
            return jsonify({"error": "Duplicate symptoms are not allowed"}), 400
        seen.add(key)
        cleaned_symptoms.append({"symptom_name": item.strip(), "normalized_symptom_key": key})
    try:
        duplicate = (admin.table("doctor_submitted_diseases")
            .select("id")
            .eq("normalized_name", normalized_name)
            .limit(1)
            .execute().data or [])
        if duplicate:
            return jsonify({"error": "A disease with this normalized name has already been submitted"}), 409
        inserted = (admin.table("doctor_submitted_diseases")
            .insert({
                "disease_name": name.strip(),
                "normalized_name": normalized_name,
                "description": description.strip(),
                "source_type": "DOCTOR_SUBMITTED",
                "review_status": "PENDING_REVIEW",
                "department_requested": department.strip(),
                "created_by": str(user.id),
            })
            .execute().data or [])
        if not inserted:
            raise RuntimeError("Disease insert returned no record")
        disease = inserted[0]
        try:
            symptom_rows = [{**item, "disease_id": disease["id"]} for item in cleaned_symptoms]
            admin.table("doctor_submitted_disease_symptoms").insert(symptom_rows).execute()
        except Exception:
            admin.table("doctor_submitted_diseases").delete().eq("id", disease["id"]).eq("created_by", str(user.id)).execute()
            raise
        return jsonify({"message": "Disease submitted for administrator review", "submission": {**disease, "symptoms": symptom_rows}}), 201
    except Exception as exc:
        if "duplicate key" in str(exc).casefold() or "unique constraint" in str(exc).casefold():
            return jsonify({"error": "A disease with this normalized name has already been submitted"}), 409
        print("DOCTOR DISEASE SUBMISSION ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to save disease submission"}), 500


@disease_management_bp.get("/api/admin/doctor-disease-submissions")
def admin_list_submitted_diseases():
    _user, admin, failure = _admin_context()
    if failure:
        return failure
    status = (request.args.get("status") or "").strip().upper()
    if status and status not in {"PENDING_REVIEW", "APPROVED", "REJECTED"}:
        return jsonify({"error": "Invalid review status"}), 400
    try:
        query = admin.table("doctor_submitted_diseases").select(
            "id, disease_name, description, source_type, review_status, department_requested, created_by, reviewed_by, reviewed_at, created_at, updated_at"
        )
        if status:
            query = query.eq("review_status", status)
        rows = query.order("created_at", desc=True).execute().data or []
        result = _attach_symptoms(admin, rows)
        doctor_ids = list({str(row["created_by"]) for row in rows if row.get("created_by")})
        if doctor_ids:
            submitters = (admin.table("staff_profiles")
                .select("user_id, full_name, staff_code, specialization")
                .in_("user_id", doctor_ids)
                .execute().data or [])
            profiles = {str(row["user_id"]): row for row in submitters}
            for row in result:
                row["submitted_by"] = profiles.get(str(row.get("created_by")))
        reviewer_ids = list({str(row["reviewed_by"]) for row in rows if row.get("reviewed_by")})
        if reviewer_ids:
            reviewers = (admin.table("staff_profiles")
                .select("user_id, full_name, staff_code")
                .in_("user_id", reviewer_ids)
                .execute().data or [])
            reviewer_map = {str(row["user_id"]): row for row in reviewers}
            for row in result:
                row["reviewed_by_profile"] = reviewer_map.get(str(row.get("reviewed_by")))
        return jsonify({"submissions": result}), 200
    except Exception as exc:
        print("ADMIN DISEASE SUBMISSION LIST ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to retrieve submitted diseases"}), 500


@disease_management_bp.patch("/api/admin/doctor-disease-submissions/<disease_id>/review")
def admin_review_submitted_disease(disease_id):
    user, admin, failure = _admin_context()
    if failure:
        return failure
    disease_id = _uuid(disease_id)
    if not disease_id:
        return jsonify({"error": "Invalid disease ID"}), 400
    data = request.get_json(silent=True)
    decision = str((data or {}).get("decision", "")).upper() if isinstance(data, dict) else ""
    if decision not in {"APPROVED", "REJECTED"}:
        return jsonify({"error": "decision must be APPROVED or REJECTED"}), 400
    try:
        row = (admin.table("doctor_submitted_diseases")
            .select("id, created_by, review_status")
            .eq("id", disease_id)
            .maybe_single().execute().data)
        if not row:
            return jsonify({"error": "Disease submission not found"}), 404
        if str(row.get("created_by")) == str(user.id):
            return jsonify({"error": "Administrators cannot review their own doctor submission"}), 403
        if row.get("review_status") != "PENDING_REVIEW":
            return jsonify({"error": "Only pending submissions can be reviewed"}), 409
        updated = (admin.table("doctor_submitted_diseases")
            .update({
                "review_status": decision,
                "reviewed_by": str(user.id),
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            .eq("id", disease_id)
            .eq("review_status", "PENDING_REVIEW")
            .execute().data or [])
        if not updated:
            return jsonify({"error": "Submission was already reviewed"}), 409
        return jsonify({"message": f"Disease {decision.lower()}", "submission": updated[0]}), 200
    except Exception as exc:
        print("ADMIN DISEASE REVIEW ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to review disease submission"}), 500


@disease_management_bp.get("/api/admin/academic-disease-management")
def admin_academic_disease_management():
    _user, admin, failure = _admin_context()
    if failure:
        return failure
    try:
        labels = get_supported_disease_labels()
        profiles = _approved_academic_doctors(admin)
        specialties = sorted({str(row.get("specialization") or "").strip() for row in profiles if row.get("specialization")}, key=str.casefold)
        eligible = _active_doctors_by_speciality(admin, specialties)
        eligible_by_id = {
            str(doctor.get("user_id")): doctor
            for group in eligible.values()
            for doctor in group
            if doctor.get("user_id")
        }
        # Keep approved profiles without a specialty visible in the payload so
        # the UI can explain why they cannot be placed under a department.
        doctor_rows = []
        for profile in profiles:
            uid = str(profile.get("user_id") or "")
            enriched = eligible_by_id.get(uid, {})
            doctor_rows.append({
                **profile,
                **enriched,
                "department_label": str(profile.get("specialization") or "").strip() or None,
                "availability_status": enriched.get("availability_status", "STATUS_NOT_RECORDED"),
                "schedule_active_now": bool(enriched.get("schedule_active_now", False)),
                "active_schedule_count": int(enriched.get("active_schedule_count", 0) or 0),
                "demo_routing_status": enriched.get("demo_routing_status", "NOT_ELIGIBLE_MISSING_SPECIALTY"),
            })
        routes = (admin.table("demo_specialty_routes")
            .select("id, presentation_key, submitted_disease_id, doctor_user_id, display_name, department, speciality, is_active, created_at")
            .execute().data or [])
        approved_submissions = (admin.table("doctor_submitted_diseases")
            .select("id, disease_name, description, department_requested, review_status, created_at, created_by")
            .eq("review_status", "APPROVED")
            .order("disease_name")
            .execute().data or [])
        approved_submissions = _attach_symptoms(admin, approved_submissions)
        submitter_ids = list({str(row["created_by"]) for row in approved_submissions if row.get("created_by")})
        if submitter_ids:
            submitters = (admin.table("staff_profiles")
                .select("user_id, full_name, staff_code, specialization, role, approval_status")
                .in_("user_id", submitter_ids)
                .eq("role", "doctor")
                .eq("approval_status", "approved")
                .execute().data or [])
            submitter_map = {str(row["user_id"]): row for row in submitters}
            for row in approved_submissions:
                row["submitted_by"] = submitter_map.get(str(row.get("created_by")))
        custom_labels_available = True
        try:
            custom_labels = (admin.table("custom_demo_disease_labels")
                .select("id, label, normalized_label, created_at")
                .order("label")
                .execute().data or [])
        except Exception as exc:
            if not _is_missing_optional_schema_object(exc):
                raise
            # Custom labels are an optional extension. Keep existing model and
            # doctor mappings readable until its additive migration is applied.
            custom_labels = []
            custom_labels_available = False
        by_doctor = {str(row["user_id"]): row for row in doctor_rows}
        by_disease = {str(row["id"]): row for row in approved_submissions}
        mappings = []
        for row in routes:
            targets = [by_doctor.get(str(row.get("doctor_user_id")))] if row.get("doctor_user_id") else [
                doctor for doctor in doctor_rows
                if str(doctor.get("specialization") or "").casefold() == str(row.get("speciality") or "").casefold()
            ]
            for doctor in targets:
                if not doctor:
                    continue
                disease = by_disease.get(str(row.get("submitted_disease_id"))) if row.get("submitted_disease_id") else None
                mappings.append({
                    **row,
                    "doctor": doctor,
                    "disease_name": disease.get("disease_name") if disease else row.get("display_name"),
                    "disease_source_type": "DOCTOR_SUBMITTED" if disease else "MODEL",
                })
        departments = _known_academic_departments(admin, profiles)
        department_sources = {}
        for profile in profiles:
            value = str(profile.get("specialization") or "").strip()
            if value:
                department_sources[value.casefold()] = {"value": value, "source": "REGISTERED_SPECIALTY"}
        for route in routes:
            value = str(route.get("department") or "").strip()
            if value:
                department_sources.setdefault(value.casefold(), {"value": value, "source": "EXISTING_MAPPING"})
        department_options = sorted(department_sources.values(), key=lambda item: item["value"].casefold())
        return jsonify({
            "model_diseases": [{"source_type": "MODEL", "presentation_key": _key(label), "disease_name": label} for label in labels],
            "approved_submitted_diseases": [{"source_type": "DOCTOR_SUBMITTED", **row} for row in approved_submissions],
            "departments": departments,
            "department_options": department_options,
            "department_source_note": "Doctor profiles do not have a separate department field. New department choices use each approved doctor's registered specialty; existing mapping labels remain available for editing.",
            "doctors": doctor_rows,
            "mappings": mappings,
            "custom_demo_labels": custom_labels,
            "custom_demo_labels_available": custom_labels_available,
            "notice": DEMO_NOTICE,
        }), 200
    except Exception as exc:
        print("ADMIN ACADEMIC DISEASE MANAGEMENT ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to load academic disease mapping data", "details": str(exc)}), 500


@disease_management_bp.post("/api/admin/academic-doctor-mappings")
def admin_create_academic_doctor_mappings():
    user, admin, failure = _admin_context()
    if failure:
        return failure
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    doctor_id = _uuid(data.get("doctor_user_id"))
    department = data.get("department")
    diseases = data.get("diseases")
    if not doctor_id or not isinstance(department, str) or not department.strip() or len(department.strip()) > 120:
        return jsonify({"error": "A valid doctor and department are required"}), 400
    if not isinstance(diseases, list) or not 1 <= len(diseases) <= 41:
        return jsonify({"error": "Select between 1 and 41 diseases"}), 400
    try:
        known_departments = _known_academic_departments(admin)
        canonical_department = next((item for item in known_departments if item.casefold() == department.strip().casefold()), None)
        if not canonical_department:
            return jsonify({"error": "Choose a department from existing academic mappings or an approved disease request"}), 400
        department = canonical_department
        doctor = next((profile for profile in _approved_academic_doctors(admin)
            if str(profile.get("user_id")) == doctor_id), None)
        if not doctor:
            return jsonify({"error": "Only approved doctors can be mapped"}), 409
        if not str(doctor.get("specialization") or "").strip():
            return jsonify({"error": "The selected doctor has no registered specialty"}), 409
        model_by_key = {_key(label): label for label in get_supported_disease_labels()}
        submitted_rows = (admin.table("doctor_submitted_diseases")
            .select("id, disease_name, review_status")
            .eq("review_status", "APPROVED")
            .execute().data or [])
        submitted_by_id = {str(row["id"]): row for row in submitted_rows}
        normalized = []
        seen = set()
        for item in diseases:
            if not isinstance(item, dict):
                return jsonify({"error": "Each disease must specify a source type and identifier"}), 400
            source = str(item.get("source_type", "")).upper()
            if source == "MODEL":
                key = _key(item.get("presentation_key"))
                if key not in model_by_key:
                    return jsonify({"error": "Model disease is not supported by the active SymbiPredict model"}), 400
                identity = (source, key)
                row = {"presentation_key": key, "submitted_disease_id": None, "display_name": model_by_key[key]}
            elif source == "DOCTOR_SUBMITTED":
                disease_id = _uuid(item.get("disease_id"))
                submission = submitted_by_id.get(disease_id or "")
                if not submission:
                    return jsonify({"error": "Only administrator-approved doctor-submitted diseases can be mapped"}), 400
                identity = (source, disease_id)
                row = {"presentation_key": None, "submitted_disease_id": disease_id, "display_name": submission["disease_name"]}
            else:
                return jsonify({"error": "Unsupported disease source type"}), 400
            if identity in seen:
                return jsonify({"error": "Duplicate diseases are not allowed in one mapping request"}), 400
            seen.add(identity)
            normalized.append(row)
        existing = (admin.table("demo_specialty_routes")
            .select("id, presentation_key, submitted_disease_id")
            .eq("doctor_user_id", doctor_id)
            .execute().data or [])
        existing_keys = {
            ("MODEL", str(row.get("presentation_key"))) if row.get("presentation_key") else ("DOCTOR_SUBMITTED", str(row.get("submitted_disease_id")))
            for row in existing
        }
        duplicates = [row for row in normalized if ("MODEL", row["presentation_key"]) in existing_keys if row["presentation_key"]]
        duplicates += [row for row in normalized if ("DOCTOR_SUBMITTED", row["submitted_disease_id"]) in existing_keys if row["submitted_disease_id"]]
        if duplicates:
            return jsonify({"error": "One or more selected diseases are already mapped to this doctor", "duplicate_count": len(duplicates)}), 409
        model_keys = [row["presentation_key"] for row in normalized if row.get("presentation_key")]
        if model_keys:
            legacy_routes = (admin.table("demo_specialty_routes")
                .select("presentation_key, department, speciality, doctor_user_id")
                .in_("presentation_key", model_keys)
                .eq("is_active", True)
                .execute().data or [])
            conflicts = [row for row in normalized if row.get("presentation_key") and any(
                route.get("presentation_key") == row["presentation_key"]
                and not route.get("doctor_user_id")
                and str(route.get("speciality") or "").casefold() == str(doctor.get("specialization") or "").casefold()
                for route in legacy_routes
            )]
            if conflicts:
                return jsonify({"error": "An active legacy specialty mapping already covers this disease and specialty. Edit that mapping to select a specific doctor."}), 409
        records = [{
            **row,
            "department": department,
            "speciality": str(doctor["specialization"]).strip(),
            "doctor_user_id": doctor_id,
            "created_by": str(user.id),
            "is_active": True,
        } for row in normalized]
        saved = admin.table("demo_specialty_routes").insert(records).execute().data or []
        return jsonify({"message": f"Created {len(saved)} academic doctor mapping(s)", "mappings": saved, "notice": DEMO_NOTICE}), 201
    except Exception as exc:
        if "duplicate key" in str(exc).casefold() or "unique constraint" in str(exc).casefold():
            return jsonify({"error": "One or more selected diseases are already mapped to this doctor"}), 409
        print("CREATE ADMIN ACADEMIC DOCTOR MAPPING ERROR:", repr(exc))
        traceback.print_exc()
        return jsonify({"error": "Unable to save academic doctor mappings"}), 500


@disease_management_bp.patch("/api/admin/academic-doctor-mappings/<mapping_id>")
def admin_update_academic_doctor_mapping(mapping_id):
    _user, admin, failure = _admin_context()
    if failure:
        return failure
    mapping_id = _uuid(mapping_id)
    if not mapping_id:
        return jsonify({"error": "Invalid mapping ID"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    current = (admin.table("demo_specialty_routes")
        .select("id, presentation_key, submitted_disease_id, doctor_user_id, department, speciality")
        .eq("id", mapping_id)
        .maybe_single().execute().data)
    if not current:
        return jsonify({"error": "Academic doctor mapping not found"}), 404
    changes = {}
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({"error": "is_active must be a boolean"}), 400
        changes["is_active"] = data["is_active"]
    if "diseases" in data:
        diseases = data["diseases"]
        if not isinstance(diseases, list) or len(diseases) != 1 or not isinstance(diseases[0], dict):
            return jsonify({"error": "Edit one disease mapping at a time"}), 400
        item = diseases[0]
        source = str(item.get("source_type", "")).upper()
        if source == "MODEL":
            key = _key(item.get("presentation_key"))
            labels = {_key(label): label for label in get_supported_disease_labels()}
            if key not in labels:
                return jsonify({"error": "Model disease is not supported by the active SymbiPredict model"}), 400
            changes.update({"presentation_key": key, "submitted_disease_id": None, "display_name": labels[key]})
        elif source == "DOCTOR_SUBMITTED":
            disease_id = _uuid(item.get("disease_id"))
            approved = (admin.table("doctor_submitted_diseases")
                .select("id, disease_name")
                .eq("id", disease_id or "")
                .eq("review_status", "APPROVED")
                .maybe_single().execute().data)
            if not approved:
                return jsonify({"error": "Only administrator-approved doctor-submitted diseases can be mapped"}), 400
            changes.update({"presentation_key": None, "submitted_disease_id": disease_id, "display_name": approved["disease_name"]})
        else:
            return jsonify({"error": "Unsupported disease source type"}), 400
    if "department" in data or "doctor_user_id" in data:
        department = data.get("department")
        doctor_id = _uuid(data.get("doctor_user_id"))
        if not isinstance(department, str) or not department.strip() or len(department.strip()) > 120 or not doctor_id:
            return jsonify({"error": "A valid department and doctor_user_id are required"}), 400
        known_departments = _known_academic_departments(admin)
        canonical_department = next((item for item in known_departments if item.casefold() == department.strip().casefold()), None)
        if not canonical_department:
            return jsonify({"error": "Choose a department from existing academic mappings or an approved disease request"}), 400
        department = canonical_department
        doctor = next((profile for profile in _approved_academic_doctors(admin)
            if str(profile.get("user_id")) == doctor_id), None)
        if not doctor:
            return jsonify({"error": "Only approved doctors can be mapped"}), 409
        changes.update({"department": department, "doctor_user_id": doctor_id, "speciality": doctor.get("specialization")})
        existing = (admin.table("demo_specialty_routes")
            .select("id, presentation_key, submitted_disease_id")
            .eq("doctor_user_id", doctor_id)
            .execute().data or [])
        candidate_key = str(changes.get("presentation_key", current.get("presentation_key"))) if changes.get("presentation_key", current.get("presentation_key")) else None
        candidate_disease_id = str(changes.get("submitted_disease_id", current.get("submitted_disease_id"))) if changes.get("submitted_disease_id", current.get("submitted_disease_id")) else None
        duplicate = any(
            str(row.get("id")) != mapping_id and (
                (candidate_key and str(row.get("presentation_key")) == candidate_key)
                or (candidate_disease_id and str(row.get("submitted_disease_id")) == candidate_disease_id)
            )
            for row in existing
        )
        if duplicate:
            return jsonify({"error": "This disease is already mapped to the selected doctor"}), 409
    elif "diseases" in data:
        doctor_id = _uuid(current.get("doctor_user_id"))
        if not doctor_id:
            return jsonify({"error": "Select an approved doctor before editing this legacy specialty mapping"}), 409
        existing = (admin.table("demo_specialty_routes")
            .select("id, presentation_key, submitted_disease_id")
            .eq("doctor_user_id", doctor_id)
            .execute().data or [])
        candidate_key = str(changes.get("presentation_key", current.get("presentation_key"))) if changes.get("presentation_key", current.get("presentation_key")) else None
        candidate_disease_id = str(changes.get("submitted_disease_id", current.get("submitted_disease_id"))) if changes.get("submitted_disease_id", current.get("submitted_disease_id")) else None
        if any(str(row.get("id")) != mapping_id and ((candidate_key and str(row.get("presentation_key")) == candidate_key) or (candidate_disease_id and str(row.get("submitted_disease_id")) == candidate_disease_id)) for row in existing):
            return jsonify({"error": "This disease is already mapped to the selected doctor"}), 409
    candidate_key = changes.get("presentation_key", current.get("presentation_key"))
    target_doctor_id = changes.get("doctor_user_id", current.get("doctor_user_id"))
    target_speciality = changes.get("speciality", current.get("speciality"))
    target_is_active = changes.get("is_active", current.get("is_active"))
    if candidate_key and target_doctor_id and target_is_active:
        legacy_routes = (admin.table("demo_specialty_routes")
            .select("id, presentation_key, department, speciality, doctor_user_id")
            .eq("presentation_key", candidate_key)
            .eq("is_active", True)
            .execute().data or [])
        if any(
            str(row.get("id")) != mapping_id
            and not row.get("doctor_user_id")
            and str(row.get("speciality") or "").casefold() == str(target_speciality or "").casefold()
            for row in legacy_routes
        ):
            return jsonify({"error": "An active legacy specialty mapping already covers this disease and department. Edit that mapping to select a doctor."}), 409
    if not changes:
        return jsonify({"error": "Provide is_active, disease, department, or doctor changes"}), 400
    changes["updated_at"] = datetime.now(timezone.utc).isoformat()
    rows = (admin.table("demo_specialty_routes")
        .update(changes)
        .eq("id", mapping_id)
        .execute().data or [])
    if not rows:
        return jsonify({"error": "Academic doctor mapping not found"}), 404
    return jsonify({"message": "Academic doctor mapping updated", "mapping": rows[0]}), 200
