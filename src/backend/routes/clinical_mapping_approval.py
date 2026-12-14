"""Doctor-authorized clinical speciality mapping approval.

Only an authenticated, approved doctor may create/approve a mapping, and the
mapping speciality must match that doctor's recorded staff specialization.
The doctor must supply a real clinical protocol/source reference and explicitly
confirm that the mapping has been clinically reviewed.

This route records clinician-supplied mappings. It does not invent clinical
rules, infer mappings from symptoms, or give administrators clinical approval.
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from config.supabase_client import get_admin_client
from services.auth_service import verify_user


clinical_mapping_approval_bp = Blueprint(
    "clinical_mapping_approval",
    __name__
)


def _clean_text(value):
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.strip().split())
    return cleaned or None


def _doctor_context():
    user, error = verify_user()

    if error:
        return None, None, None, (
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
            return None, None, None, (
                jsonify({
                    "error": "Only doctors may approve clinical speciality mappings"
                }),
                403
            )

        profile_result = (
            client.table("staff_profiles")
            .select("user_id, role, approval_status, specialization")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        profile = profile_result.data or {}

        if (
            profile.get("role") != "doctor"
            or profile.get("approval_status") != "approved"
        ):
            return None, None, None, (
                jsonify({"error": "An approved doctor profile is required"}),
                403
            )

        doctor_speciality = _clean_text(profile.get("specialization"))
        if not doctor_speciality:
            return None, None, None, (
                jsonify({
                    "error": (
                        "Your doctor profile has no specialization. "
                        "Ask the administrator to complete your staff profile "
                        "before approving speciality mappings."
                    )
                }),
                409
            )

        return user, client, doctor_speciality, None

    except Exception as exc:
        print("CLINICAL MAPPING APPROVAL AUTH ERROR:", repr(exc))
        return None, None, None, (
            jsonify({"error": "Unable to verify doctor permissions"}),
            500
        )


@clinical_mapping_approval_bp.post("/api/doctor/clinical-routes")
def approve_clinical_route():
    """Create an approved route after explicit review by a matching doctor."""

    user, client, doctor_speciality, failure = _doctor_context()
    if failure:
        return failure

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON request body is required"}), 400

    presentation_key = _clean_text(data.get("presentation_key"))
    department = _clean_text(data.get("department"))
    speciality = _clean_text(data.get("speciality"))
    source_reference = _clean_text(data.get("source_reference"))

    if not all((presentation_key, department, speciality, source_reference)):
        return jsonify({
            "error": (
                "presentation_key, department, speciality and "
                "source_reference are required"
            )
        }), 400

    if len(presentation_key) > 160:
        return jsonify({"error": "presentation_key must be 160 characters or fewer"}), 400

    if data.get("clinical_review_confirmed") is not True:
        return jsonify({
            "error": (
                "clinical_review_confirmed must be true after the doctor "
                "has reviewed the mapping against the cited clinical source"
            )
        }), 400

    if speciality.casefold() != doctor_speciality.casefold():
        return jsonify({
            "error": (
                "Doctors may approve mappings only for their recorded "
                "specialization"
            ),
            "doctor_specialization": doctor_speciality,
            "submitted_speciality": speciality,
        }), 403

    # Keep the lookup key normalized because the nurse assignment route uses
    # the same lower-case key for its exact database lookup.
    presentation_key = presentation_key.casefold()

    approval_record = {
        "presentation_key": presentation_key,
        "department": department,
        "speciality": doctor_speciality,
        "approval_status": "APPROVED",
        "source_reference": source_reference,
        "approved_by": str(user.id),
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "is_active": True,
    }

    try:
        existing_result = (
            client.table("clinical_specialty_routes")
            .select("id, approval_status, is_active")
            .eq("presentation_key", presentation_key)
            .maybe_single()
            .execute()
        )
        existing = existing_result.data

        if existing:
            if existing.get("approval_status") == "PENDING":
                saved_result = (
                    client.table("clinical_specialty_routes")
                    .update(approval_record)
                    .eq("id", existing["id"])
                    .eq("approval_status", "PENDING")
                    .execute()
                )
                saved_rows = saved_result.data or []
                if not saved_rows:
                    return jsonify({
                        "error": "Pending mapping changed before approval; refresh and try again"
                    }), 409
                return jsonify({
                    "message": "Clinical speciality mapping approved",
                    "route": saved_rows[0],
                }), 200

            return jsonify({
                "error": (
                    "A mapping with this presentation_key already exists. "
                    "Do not overwrite an approved or rejected mapping; "
                    "request an authorized review of the existing record."
                ),
                "existing_status": existing.get("approval_status"),
                "existing_is_active": existing.get("is_active"),
            }), 409

        saved_result = (
            client.table("clinical_specialty_routes")
            .insert(approval_record)
            .execute()
        )
        saved_rows = saved_result.data or []

        if not saved_rows:
            raise RuntimeError("Supabase did not return the inserted mapping")

        return jsonify({
            "message": "Clinical speciality mapping approved",
            "route": saved_rows[0],
        }), 201

    except Exception as exc:
        print("CLINICAL MAPPING APPROVAL ERROR:", repr(exc))
        error_text = str(exc).lower()
        if "duplicate key" in error_text or "unique constraint" in error_text:
            return jsonify({
                "error": "This presentation_key already exists. Refresh the route list before retrying."
            }), 409
        return jsonify({
            "error": "Unable to save the clinical speciality mapping"
        }), 500
