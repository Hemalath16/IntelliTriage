"""Admin APIs for the ML-supported disease candidate catalogue.

This catalogue tracks model labels only. It does not approve clinical routes.
Clinical routing remains exclusively controlled by clinical_specialty_routes.
"""

import re
from flask import Blueprint, jsonify, request

from services.auth_service import verify_user
from config.supabase_client import get_admin_client


ml_disease_catalogue_bp = Blueprint("ml_disease_catalogue", __name__)

TABLE_NAME = "ml_disease_candidate_catalogue"
CLINICAL_ROUTES_TABLE = "clinical_specialty_routes"
MODEL_REVIEW_STATUSES = {
    "REQUIRES_CLINICAL_REVIEW",
    "IN_REVIEW",
    "REVIEWED_PENDING_ROUTING_APPROVAL",
}
EDITABLE_REVIEW_STATUSES = {
    "REQUIRES_CLINICAL_REVIEW",
    "IN_REVIEW",
}
KEY_PATTERN = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
SEARCH_PATTERN = re.compile(r"^[A-Za-z0-9 _-]{1,80}$")

CATALOGUE_FIELDS = (
    "presentation_key, display_name, source_label, dataset_name, "
    "target_column, model_version, speciality, department, review_status, "
    "clinical_source_reference, reviewed_by, reviewed_at, "
    "is_supported_by_model, created_at, updated_at"
)

CREATE_FIELDS = {
    "presentation_key",
    "display_name",
    "source_label",
    "dataset_name",
    "target_column",
    "model_version",
    "is_supported_by_model",
}

UPDATE_FIELDS = {
    "display_name",
    "source_label",
    "dataset_name",
    "target_column",
    "model_version",
    "is_supported_by_model",
    "review_status",
}

PROTECTED_FIELDS = {
    "speciality",
    "department",
    "clinical_source_reference",
    "reviewed_by",
    "reviewed_at",
    "approval_status",
    "is_active",
}


def _admin_context():
    """Use the same verify_user + user_roles admin check as routes.admin."""
    user, error = verify_user()

    if error:
        return None, None, (jsonify({"error": error}), 401)

    try:
        client = get_admin_client()
        role_response = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .maybe_single()
            .execute()
        )
        role_record = role_response.data

        if not role_record or str(role_record.get("role", "")).lower() != "admin":
            return None, None, (
                jsonify({"error": "Administrator access required"}),
                403,
            )

        return user, client, None

    except Exception as exc:
        print("ML CATALOGUE ADMIN AUTH ERROR:", repr(exc))
        return None, None, (
            jsonify({"error": "Unable to verify administrator permissions"}),
            500,
        )


def _json_body():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, (jsonify({"error": "Request body must be a JSON object"}), 400)
    return body, None


def _required_text(body, field, max_length=200):
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        return None, f"'{field}' is required and must be a non-empty string"
    value = value.strip()
    if len(value) > max_length:
        return None, f"'{field}' must be {max_length} characters or fewer"
    return value, None


def _validate_supported_flag(value):
    if not isinstance(value, bool):
        return None, "'is_supported_by_model' must be true or false"
    return value, None


def _attach_active_clinical_routes(client, candidates):
    """Attach separately approved clinical routes for display only."""
    if not candidates:
        return candidates

    keys = [row.get("presentation_key") for row in candidates if row.get("presentation_key")]
    route_map = {key: [] for key in keys}

    if keys:
        route_response = (
            client.table(CLINICAL_ROUTES_TABLE)
            .select("presentation_key, speciality, department, approval_status, is_active")
            .in_("presentation_key", keys)
            .eq("approval_status", "APPROVED")
            .eq("is_active", True)
            .execute()
        )

        for route in route_response.data or []:
            route_map.setdefault(route.get("presentation_key"), []).append({
                "speciality": route.get("speciality"),
                "department": route.get("department"),
            })

    for row in candidates:
        approved_routes = route_map.get(row.get("presentation_key"), [])
        row["active_approved_routes"] = approved_routes
        row["active_approved_route_count"] = len(approved_routes)
        row["effective_routing_status"] = (
            "APPROVED_MAPPING_EXISTS_CHECK_DETAILS"
            if approved_routes
            else "AWAITING_CLINICAL_MAPPING"
        )

    return candidates


def _get_candidate(client, presentation_key):
    response = (
        client.table(TABLE_NAME)
        .select(CATALOGUE_FIELDS)
        .eq("presentation_key", presentation_key)
        .maybe_single()
        .execute()
    )
    return response.data


@ml_disease_catalogue_bp.route("/api/admin/ml-disease-catalogue", methods=["GET"])
def list_ml_disease_candidates():
    """List/search/filter model candidates and show approved-route status."""
    _, client, failure = _admin_context()
    if failure:
        return failure

    try:
        try:
            limit = int(request.args.get("limit", 50))
            offset = int(request.args.get("offset", 0))
        except (TypeError, ValueError):
            return jsonify({"error": "limit and offset must be integers"}), 400

        if limit < 1 or limit > 100 or offset < 0:
            return jsonify({"error": "limit must be 1-100 and offset must be 0 or greater"}), 400

        query = client.table(TABLE_NAME).select(CATALOGUE_FIELDS, count="exact")

        search = (request.args.get("q") or "").strip()
        if search:
            if not SEARCH_PATTERN.fullmatch(search):
                return jsonify({"error": "Search supports letters, numbers, spaces, underscores and hyphens only"}), 400
            pattern = f"%{search}%"
            query = query.or_(
                f"presentation_key.ilike.{pattern},"
                f"display_name.ilike.{pattern},"
                f"source_label.ilike.{pattern}"
            )

        review_status = (request.args.get("review_status") or "").strip().upper()
        if review_status:
            if review_status not in MODEL_REVIEW_STATUSES:
                return jsonify({"error": "Invalid review_status filter"}), 400
            query = query.eq("review_status", review_status)

        supported_filter = request.args.get("is_supported_by_model")
        if supported_filter is not None and supported_filter != "":
            normalized = supported_filter.strip().lower()
            if normalized not in {"true", "false"}:
                return jsonify({"error": "is_supported_by_model must be true or false"}), 400
            query = query.eq("is_supported_by_model", normalized == "true")

        response = (
            query.order("display_name")
            .range(offset, offset + limit - 1)
            .execute()
        )

        candidates = _attach_active_clinical_routes(client, response.data or [])
        total = response.count if response.count is not None else len(candidates)

        return jsonify({
            "message": "ML disease candidate catalogue retrieved successfully",
            "candidates": candidates,
            "pagination": {
                "total": total,
                "limit": limit,
                "offset": offset,
                "has_more": offset + len(candidates) < total,
            },
            "note": "Catalogue entries do not authorize clinical routing. Only active APPROVED rows in clinical_specialty_routes are used for clinical routing.",
        }), 200

    except Exception as exc:
        print("ML CATALOGUE LIST ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve ML disease candidates"}), 500


@ml_disease_catalogue_bp.route(
    "/api/admin/ml-disease-catalogue/<string:presentation_key>",
    methods=["GET"],
)
def get_ml_disease_candidate(presentation_key):
    _, client, failure = _admin_context()
    if failure:
        return failure

    try:
        candidate = _get_candidate(client, presentation_key)
        if not candidate:
            return jsonify({"error": "Disease candidate not found"}), 404

        candidate = _attach_active_clinical_routes(client, [candidate])[0]
        return jsonify({"candidate": candidate}), 200

    except Exception as exc:
        print("ML CATALOGUE DETAIL ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve disease candidate"}), 500


@ml_disease_catalogue_bp.route("/api/admin/ml-disease-catalogue", methods=["POST"])
def create_ml_disease_candidate():
    """Register a label only after a new validated model version supports it."""
    user, client, failure = _admin_context()
    if failure:
        return failure

    body, body_error = _json_body()
    if body_error:
        return body_error

    forbidden = sorted(PROTECTED_FIELDS.intersection(body.keys()))
    if forbidden:
        return jsonify({
            "error": "Clinical speciality/approval fields cannot be set through the catalogue API",
            "protected_fields": forbidden,
        }), 400

    unknown = sorted(set(body.keys()) - CREATE_FIELDS)
    if unknown:
        return jsonify({"error": "Unsupported fields in request", "fields": unknown}), 400

    key, error = _required_text(body, "presentation_key", 100)
    if error:
        return jsonify({"error": error}), 400
    key = key.lower()
    if not KEY_PATTERN.fullmatch(key):
        return jsonify({"error": "presentation_key must be lowercase words separated by single underscores"}), 400

    display_name, error = _required_text(body, "display_name", 160)
    if error:
        return jsonify({"error": error}), 400
    source_label, error = _required_text(body, "source_label", 160)
    if error:
        return jsonify({"error": error}), 400
    dataset_name, error = _required_text(body, "dataset_name", 120)
    if error:
        return jsonify({"error": error}), 400
    target_column, error = _required_text(body, "target_column", 120)
    if error:
        return jsonify({"error": error}), 400
    model_version, error = _required_text(body, "model_version", 160)
    if error:
        return jsonify({"error": error}), 400

    supported, error = _validate_supported_flag(body.get("is_supported_by_model"))
    if error:
        return jsonify({"error": error}), 400

    try:
        existing = _get_candidate(client, key)
        if existing:
            return jsonify({"error": "presentation_key already exists"}), 409

        payload = {
            "presentation_key": key,
            "display_name": display_name,
            "source_label": source_label,
            "dataset_name": dataset_name,
            "target_column": target_column,
            "model_version": model_version,
            "is_supported_by_model": supported,
            "speciality": None,
            "department": None,
            "review_status": "REQUIRES_CLINICAL_REVIEW",
            "clinical_source_reference": None,
            "reviewed_by": None,
            "reviewed_at": None,
        }

        result = client.table(TABLE_NAME).insert(payload).execute()
        created_rows = result.data or []
        if not created_rows:
            return jsonify({"error": "Candidate insert returned no record"}), 500

        return jsonify({
            "message": "ML disease candidate registered. Clinical mapping review is still required.",
            "candidate": created_rows[0],
            "created_by": str(user.id),
        }), 201

    except Exception as exc:
        print("ML CATALOGUE CREATE ERROR:", repr(exc))
        return jsonify({"error": "Unable to create ML disease candidate"}), 500


@ml_disease_catalogue_bp.route(
    "/api/admin/ml-disease-catalogue/<string:presentation_key>",
    methods=["PATCH"],
)
def update_ml_disease_candidate(presentation_key):
    """Update catalogue metadata; clinical routing fields remain protected."""
    _, client, failure = _admin_context()
    if failure:
        return failure

    body, body_error = _json_body()
    if body_error:
        return body_error
    if not body:
        return jsonify({"error": "At least one editable field is required"}), 400

    forbidden = sorted(PROTECTED_FIELDS.intersection(body.keys()))
    if forbidden:
        return jsonify({
            "error": "Clinical speciality/approval fields cannot be changed through the catalogue API",
            "protected_fields": forbidden,
        }), 400

    unknown = sorted(set(body.keys()) - UPDATE_FIELDS)
    if unknown:
        return jsonify({"error": "Unsupported fields in request", "fields": unknown}), 400

    payload = {}
    text_limits = {
        "display_name": 160,
        "source_label": 160,
        "dataset_name": 120,
        "target_column": 120,
        "model_version": 160,
    }

    for field, max_length in text_limits.items():
        if field in body:
            value, error = _required_text(body, field, max_length)
            if error:
                return jsonify({"error": error}), 400
            payload[field] = value

    if "is_supported_by_model" in body:
        supported, error = _validate_supported_flag(body["is_supported_by_model"])
        if error:
            return jsonify({"error": error}), 400
        payload["is_supported_by_model"] = supported

    if "review_status" in body:
        status = body["review_status"]
        if not isinstance(status, str):
            return jsonify({"error": "review_status must be a string"}), 400
        status = status.strip().upper()
        if status not in EDITABLE_REVIEW_STATUSES:
            return jsonify({
                "error": "This API can set only REQUIRES_CLINICAL_REVIEW or IN_REVIEW. Final review and routing approval must use the separate clinical review workflow."
            }), 400
        payload["review_status"] = status

    if not payload:
        return jsonify({"error": "No valid changes supplied"}), 400

    try:
        existing = _get_candidate(client, presentation_key)
        if not existing:
            return jsonify({"error": "Disease candidate not found"}), 404

        result = (
            client.table(TABLE_NAME)
            .update(payload)
            .eq("presentation_key", presentation_key)
            .execute()
        )
        updated_rows = result.data or []
        if not updated_rows:
            return jsonify({"error": "Candidate update returned no record"}), 500

        candidate = _attach_active_clinical_routes(client, [updated_rows[0]])[0]
        return jsonify({
            "message": "ML disease candidate updated successfully",
            "candidate": candidate,
        }), 200

    except Exception as exc:
        print("ML CATALOGUE UPDATE ERROR:", repr(exc))
        return jsonify({"error": "Unable to update ML disease candidate"}), 500
