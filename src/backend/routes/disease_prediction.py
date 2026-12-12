
from datetime import date, datetime
from uuid import UUID
import traceback

from flask import Blueprint, jsonify, request

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client

from services.disease_prediction_service import (
    PredictionUnavailable,
    predict_disease,
)


disease_prediction_bp = Blueprint(
    "disease_prediction",
    __name__,
)


def valid_uuid(value):
    try:
        UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def calculate_age(value):
    if not value:
        return None

    try:
        if isinstance(value, datetime):
            dob = value.date()
        elif isinstance(value, date):
            dob = value
        else:
            dob = date.fromisoformat(str(value)[:10])

        today = date.today()

        if dob > today:
            return None

        return (
            today.year
            - dob.year
            - ((today.month, today.day) < (dob.month, dob.day))
        )

    except (ValueError, TypeError):
        return None


def prediction_context():

    user, error = verify_user()

    if error:
        return None, None, (
            jsonify({"error": error}),
            401
        )

    auth_header = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        return None, None, (
            jsonify({"error": "Authentication token is required"}),
            401
        )

    token = auth_header.split(" ", 1)[1].strip()

    try:
        client = get_authenticated_client(token)

        role_result = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
        )

        if not role_result.data:
            return None, None, (
                jsonify({"error": "User role not found"}),
                403
            )

        role = role_result.data[0].get("role")

        if role not in ("nurse", "doctor"):
            return None, None, (
                jsonify({"error": "Clinical staff access required"}),
                403
            )

        return user, client, None

    except Exception as exc:
        print("PREDICTION AUTH ERROR:", repr(exc))
        traceback.print_exc()

        return None, None, (
            jsonify({"error": "Unable to verify clinical staff access"}),
            500
        )


@disease_prediction_bp.route(
    "/api/nurse/visits/<visit_id>/predict-disease",
    methods=["POST"]
)
def predict_patient_disease(visit_id):

    user, client, failure = prediction_context()

    if failure:
        return failure

    data = request.get_json(silent=True) or {}

    patient_id = data.get("patient_id")
    assessment_id = data.get("assessment_id")

    if not all([
        valid_uuid(patient_id),
        valid_uuid(visit_id),
        valid_uuid(assessment_id),
    ]):
        return jsonify({
            "error": (
                "Valid patient_id, visit_id and assessment_id are required"
            )
        }), 400

    try:

        # 1. Load patient.
        patient_result = (
            client.table("patients")
            .select("id, date_of_birth, gender")
            .eq("id", patient_id)
            .limit(1)
            .execute()
        )

        if not patient_result.data:
            return jsonify({"error": "Patient not found"}), 404

        patient = dict(patient_result.data[0])
        patient["age"] = calculate_age(
            patient.get("date_of_birth")
        )

        # 2. Confirm that this visit belongs to this patient.
        visit_result = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .limit(1)
            .execute()
        )

        if not visit_result.data:
            return jsonify({"error": "Visit not found"}), 404

        if str(visit_result.data[0]["patient_id"]) != str(patient_id):
            return jsonify({
                "error": "Visit does not belong to the selected patient"
            }), 403

        # 3. Confirm that the assessment session has saved observations.
        observation_result = (
            client.table("clinical_observations")
            .select(
                "observation_code, observation_name, value_type, "
                "status, boolean_value, numeric_value, "
                "text_value, unit, recorded_at"
            )
            .eq("visit_id", visit_id)
            .eq("assessment_id", assessment_id)
            .order("recorded_at", desc=True)
            .execute()
        )

        observations = observation_result.data or []

        if not observations:
            return jsonify({
                "error": (
                    "Save clinical observations for this assessment "
                    "before requesting a prediction."
                ),
                "prediction_status": "INPUTS_NOT_SAVED"
            }), 409

        # 4. Load symptoms saved for the visit.
        symptom_result = (
            client.table("patient_symptoms")
            .select(
                "symptom_name, description, duration, severity"
            )
            .eq("visit_id", visit_id)
            .execute()
        )

        symptoms = symptom_result.data or []

        # 5. Load the latest saved vital signs.
        vital_result = (
            client.table("vital_signs")
            .select("*")
            .eq("visit_id", visit_id)
            .order("recorded_at", desc=True)
            .limit(1)
            .execute()
        )

        vital_records = vital_result.data or []

        vital_signs = (
            vital_records[0]
            if vital_records
            else {}
        )

        # 6. Run only an approved model.
        prediction = predict_disease(
            client=client,
            patient=patient,
            symptoms=symptoms,
            vital_signs=vital_signs,
            observations=observations,
        )

        # 7. Save the output against this exact patient, visit
        # and clinical review session.
        record = {
            "patient_id": patient_id,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "model_version": prediction["model_version"],
            "feature_schema_version": (
                prediction["feature_schema_version"]
            ),
            "prediction_output": prediction["prediction_output"],
            "artifact_sha256": prediction["artifact_sha256"],
            "created_by": str(user.id),
        }

        saved = (
            client.table("disease_prediction_results")
            .upsert(
                record,
                on_conflict="assessment_id,model_version"
            )
            .execute()
        )

        if not saved.data:
            raise RuntimeError(
                "Prediction was not returned after saving."
            )

        return jsonify({
            "message": "Patient-specific prediction saved",
            "prediction": {
                "model_version": prediction["model_version"],
                "feature_schema_version": (
                    prediction["feature_schema_version"]
                ),
                "prediction_output": prediction["prediction_output"],
            },
            "saved_record": saved.data[0],
        }), 200

    except PredictionUnavailable as exc:
        return jsonify({
            "error": str(exc),
            "prediction_status": "NOT_AVAILABLE"
        }), 503

    except Exception as exc:
        print("DISEASE PREDICTION ERROR:", repr(exc))
        traceback.print_exc()

        return jsonify({
            "error": "Unable to generate or save disease prediction"
        }), 500

