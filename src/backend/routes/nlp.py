
from flask import Blueprint, request, jsonify
from uuid import UUID
import re

from services.auth_service import verify_user
from config.supabase_client import get_authenticated_client
from services.nlp_service import (
    preprocess_symptom_text,
    extract_symptoms
)

nlp_bp = Blueprint("nlp", __name__)


def normalize_symptom(value):
    """Normalize symptom names for duplicate comparison."""
    if not isinstance(value, str):
        return ""

    return re.sub(r"\s+", " ", value.strip().casefold())


def get_clinical_client(user):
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

    role = role_result.data["role"]

    if role not in ["nurse", "doctor"]:
        return None, None

    return client, role


# 1. Preprocess and extract symptoms
@nlp_bp.route("/api/nlp/preprocess", methods=["POST"])
def preprocess_symptoms():

    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    symptom_text = data.get("symptom_text")

    if not isinstance(symptom_text, str) or not symptom_text.strip():
        return jsonify({
            "error": "A valid symptom description is required"
        }), 400

    try:
        client, role = get_clinical_client(user)

        if not client:
            return jsonify({
                "error": "Only nurses and doctors can process symptoms"
            }), 403

        preprocessing_result = preprocess_symptom_text(symptom_text)
        extraction_result = extract_symptoms(symptom_text)

        return jsonify({
            "message": "Symptom processing and extraction successful",
            "nlp_result": {
                **preprocessing_result,
                "extraction": extraction_result
            }
        }), 200

    except Exception as error:
        print("NLP PROCESSING ERROR:", repr(error))

        return jsonify({
            "error": "Unable to process symptom description"
        }), 500


# 2. Extract symptoms and save only new symptoms
@nlp_bp.route("/api/nlp/extract-and-save", methods=["POST"])
def extract_and_save_symptoms():

    user, error = verify_user()

    if error:
        return jsonify({"error": error}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request data is required"}), 400

    patient_id = data.get("patient_id")
    visit_id = data.get("visit_id")
    symptom_text = data.get("symptom_text")

    if not patient_id or not visit_id:
        return jsonify({
            "error": "Patient ID and visit ID are required"
        }), 400

    if not isinstance(symptom_text, str) or not symptom_text.strip():
        return jsonify({
            "error": "Valid symptom text is required"
        }), 400

    try:
        UUID(str(patient_id))
        UUID(str(visit_id))
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid patient ID or visit ID"
        }), 400

    try:
        client, role = get_clinical_client(user)

        if not client:
            return jsonify({
                "error": "Only nurses and doctors can save symptoms"
            }), 403

        # Verify patient exists
        patient_result = (
            client.table("patients")
            .select("id")
            .eq("id", patient_id)
            .single()
            .execute()
        )

        if not patient_result.data:
            return jsonify({"error": "Patient not found"}), 404

        # Verify visit belongs to the patient
        visit_result = (
            client.table("visits")
            .select("id, patient_id")
            .eq("id", visit_id)
            .single()
            .execute()
        )

        if visit_result.data["patient_id"] != patient_id:
            return jsonify({
                "error": "Visit does not belong to this patient"
            }), 400

        # Extract symptoms
        extraction_result = extract_symptoms(symptom_text)
        extracted_symptoms = extraction_result.get(
            "extracted_symptoms", []
        )

        if not extracted_symptoms:
            return jsonify({
                "message": "No recognised symptoms were extracted",
                "patient_id": patient_id,
                "visit_id": visit_id,
                "saved_symptoms": [],
                "skipped_duplicates": [],
                "extraction": extraction_result
            }), 200

        # Retrieve existing symptoms for this visit
        existing_result = (
            client.table("patient_symptoms")
            .select("symptom_name")
            .eq("visit_id", visit_id)
            .execute()
        )

        existing_symptoms = {
            normalize_symptom(item.get("symptom_name"))
            for item in (existing_result.data or [])
            if item.get("symptom_name")
        }

        new_symptoms = []
        skipped_duplicates = []
        processed_symptoms = set()

        # Compare existing and newly extracted symptoms
        for symptom in extracted_symptoms:

            if not isinstance(symptom, str) or not symptom.strip():
                continue

            normalized = normalize_symptom(symptom)

            if not normalized:
                continue

            if normalized in existing_symptoms or normalized in processed_symptoms:
                skipped_duplicates.append(symptom)
                continue

            new_symptoms.append(symptom.strip())
            processed_symptoms.add(normalized)

        # No new records to insert
        if not new_symptoms:
            return jsonify({
                "message": "All extracted symptoms already exist for this visit",
                "patient_id": patient_id,
                "visit_id": visit_id,
                "extracted_symptoms": extracted_symptoms,
                "saved_symptoms": [],
                "skipped_duplicates": skipped_duplicates,
                "extraction": extraction_result
            }), 200

        duration = extraction_result.get("detected_duration")

        symptom_records = [
            {
                "visit_id": visit_id,
                "symptom_name": symptom,
                "description": symptom_text.strip(),
                "duration": duration,
                "recorded_by": user.id
            }
            for symptom in new_symptoms
        ]

        # Insert only new symptoms
        result = (
            client.table("patient_symptoms")
            .insert(symptom_records)
            .execute()
        )

        return jsonify({
            "message": "New symptoms extracted and saved successfully",
            "patient_id": patient_id,
            "visit_id": visit_id,
            "extracted_symptoms": extracted_symptoms,
            "saved_symptoms": result.data,
            "skipped_duplicates": skipped_duplicates,
            "extraction": extraction_result
        }), 201

    except Exception as error:
        print("NLP EXTRACT AND SAVE ERROR:", repr(error))

        return jsonify({
            "error": "Unable to extract and save symptoms"
        }), 500
