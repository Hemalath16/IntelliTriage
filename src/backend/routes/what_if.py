
from flask import Blueprint, request, jsonify

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client
from services.what_if_service import simulate_assessment

what_if_bp = Blueprint("what_if", __name__)


@what_if_bp.route("/api/triage/what-if", methods=["POST"])
def run_what_if_simulation():

    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Simulation data is required"}), 400

    original_symptoms = data.get("original_symptoms", [])
    original_vitals = data.get("original_vitals", {})
    modified_symptoms = data.get("modified_symptoms", [])
    modified_vitals = data.get("modified_vitals", {})

    if not isinstance(original_symptoms, list):
        return jsonify({"error": "Original symptoms must be a list"}), 400

    if not isinstance(modified_symptoms, list):
        return jsonify({"error": "Modified symptoms must be a list"}), 400

    if not isinstance(original_vitals, dict):
        return jsonify({"error": "Original vital signs must be an object"}), 400

    if not isinstance(modified_vitals, dict):
        return jsonify({"error": "Modified vital signs must be an object"}), 400

    try:
        auth_header = request.headers.get("Authorization")
        token = auth_header.split(" ", 1)[1]

        client = get_authenticated_client(token)

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", user.id)
            .single()
            .execute()
        )

        if role_result.data["role"] not in ["nurse", "doctor"]:
            return jsonify({
                "error": "Only nurses and doctors can run simulations"
            }), 403

        result = simulate_assessment(
            original_symptoms,
            original_vitals,
            modified_symptoms,
            modified_vitals
        )

        return jsonify({
            "message": "What-If simulation inputs processed successfully",
            "simulation": result
        }), 200

    except Exception as error:
        print("WHAT-IF SIMULATION ERROR:", repr(error))

        return jsonify({
            "error": "Unable to process simulation"
        }), 500
