
import hashlib
import os
from datetime import date, datetime
from pathlib import Path

import joblib
import pandas as pd


class PredictionUnavailable(Exception):
    pass


def sha256_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for block in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


def calculate_age(date_of_birth):

    if not date_of_birth:
        return None

    try:
        if isinstance(date_of_birth, datetime):
            dob = date_of_birth.date()
        elif isinstance(date_of_birth, date):
            dob = date_of_birth
        else:
            dob = date.fromisoformat(
                str(date_of_birth)[:10]
            )

        today = date.today()

        if dob > today:
            return None

        return (
            today.year
            - dob.year
            - (
                (today.month, today.day)
                < (dob.month, dob.day)
            )
        )

    except (ValueError, TypeError):
        return None


def load_approved_artifact(client):

    enabled = (
        os.getenv(
            "DISEASE_PREDICTION_ENABLED",
            "false",
        ).strip().lower() == "true"
    )

    if not enabled:
        raise PredictionUnavailable(
            "Disease prediction is disabled. "
            "No approved clinical model is enabled."
        )

    model_path = Path(
        os.getenv(
            "DISEASE_MODEL_PATH",
            "ml/models/intellitriage_disease_model.joblib",
        )
    )

    if not model_path.is_file():
        raise PredictionUnavailable(
            "The configured disease model file was not found."
        )

    artifact_hash = sha256_file(model_path)

    try:
        artifact = joblib.load(model_path)
    except Exception as exc:
        raise PredictionUnavailable(
            "Unable to load the disease model artifact."
        ) from exc

    model_version = artifact.get("model_version")
    schema_version = artifact.get(
        "feature_schema_version"
    )

    if not model_version or not schema_version:
        raise PredictionUnavailable(
            "Model metadata is incomplete."
        )

    # The model registry must approve this exact artifact.
    registry_result = (
        client.table(
            "disease_prediction_model_registry"
        )
        .select(
            "model_version, artifact_sha256, "
            "feature_schema_version, status, "
            "approval_reference, approved_at"
        )
        .eq("model_version", model_version)
        .eq("artifact_sha256", artifact_hash)
        .eq("feature_schema_version", schema_version)
        .eq("status", "CLINICALLY_APPROVED")
        .limit(1)
        .execute()
    )

    if not registry_result.data:
        raise PredictionUnavailable(
            "This model has no matching clinical approval "
            "record for its exact file hash and feature schema."
        )

    approval = registry_result.data[0]

    if (
        not approval.get("approval_reference")
        or not approval.get("approved_at")
    ):
        raise PredictionUnavailable(
            "Model approval metadata is incomplete."
        )

    if not hasattr(artifact.get("model"), "predict_proba"):
        raise PredictionUnavailable(
            "The approved model does not support the required score output."
        )

    return artifact, artifact_hash, approval


def normalize_text(value):
    return " ".join(
        str(value or "").strip().casefold().split()
    )


def get_observation_value(feature, observations):

    code = feature.get("observation_code")

    if not code:
        return None

    matched = [
        item
        for item in observations
        if item.get("observation_code") == code
    ]

    if not matched:
        return None

    # The caller loads newest observations first.
    item = matched[0]

    status = str(
        item.get("status") or ""
    ).upper()

    feature_type = feature.get("type")

    if feature_type == "binary":
        if status == "YES":
            return 1
        if status == "NO":
            return 0
        return None

    if feature_type == "numeric":
        return item.get("numeric_value")

    if feature_type == "categorical":
        if status in ("UNKNOWN", "NOT_ASSESSED"):
            return None
        return status

    return None


def get_symptom_value(feature, symptoms):

    expected = normalize_text(
        feature.get("symptom_name")
    )

    if not expected:
        return None

    if not symptoms:
        return None

    found = any(
        normalize_text(item.get("symptom_name"))
        == expected
        for item in symptoms
    )

    if found:
        return 1

    # Absence is negative only when the feature schema explicitly
    # confirms that the captured symptom list is complete.
    if feature.get("absence_means_false") is True:
        return 0

    return None


def build_feature_row(
    artifact,
    patient,
    symptoms,
    vital_signs,
    observations,
):

    definitions = artifact.get("features") or []

    if not definitions:
        raise PredictionUnavailable(
            "The model has no feature definitions."
        )

    patient_data = dict(patient or {})

    patient_data["age"] = calculate_age(
        patient_data.get("date_of_birth")
    )

    vital_data = vital_signs or {}
    symptom_data = symptoms or []
    observation_data = observations or []

    row = {}

    for feature in definitions:

        name = feature["name"]
        source = feature["source"]
        field = feature.get("field")

        value = None

        if source == "patient":
            value = patient_data.get(field)

        elif source == "vital":
            value = vital_data.get(field)

        elif source == "symptom":
            value = get_symptom_value(
                feature,
                symptom_data,
            )

        elif source == "observation":
            value = get_observation_value(
                feature,
                observation_data,
            )

        else:
            raise PredictionUnavailable(
                f"Unsupported feature source: {source}"
            )

        if value in ("", "UNKNOWN", "NOT_ASSESSED"):
            value = None

        if value is not None and feature["type"] in (
            "numeric",
            "binary",
        ):
            try:
                value = float(value)
            except (ValueError, TypeError):
                value = None

        if value is not None and feature["type"] == "categorical":
            value = str(value)

        row[name] = value

    return pd.DataFrame(
        [row],
        columns=[item["name"] for item in definitions],
    )


def predict_disease(
    client,
    patient,
    symptoms,
    vital_signs,
    observations,
):

    artifact, artifact_hash, approval = (
        load_approved_artifact(client)
    )

    feature_frame = build_feature_row(
        artifact,
        patient,
        symptoms,
        vital_signs,
        observations,
    )

    model = artifact["model"]

    try:
        scores = model.predict_proba(feature_frame)[0]
        classes = model.classes_
    except Exception as exc:
        raise PredictionUnavailable(
            "The model could not evaluate this patient's saved features."
        ) from exc

    ranked = sorted(
        zip(classes, scores),
        key=lambda item: float(item[1]),
        reverse=True,
    )[:3]

    output = [
        {
            "condition": str(label),
            "model_score": round(float(score), 4),
        }
        for label, score in ranked
    ]

    return {
        "model_version": artifact["model_version"],
        "feature_schema_version": (
            artifact["feature_schema_version"]
        ),
        "artifact_sha256": artifact_hash,
        "approval_reference": (
            approval["approval_reference"]
        ),
        "prediction_output": output,
    }
