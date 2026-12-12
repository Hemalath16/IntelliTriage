"""Research-only sparse symptom candidate prediction service for IntelliTriage."""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib

MODEL_VERSION = "intellitriage-symbipredict-sparse-symptoms-v1"
FEATURE_SCHEMA_VERSION = "symbipredict-sparse-symptom-schema-v1"
SCORE_TYPE = "logistic_regression_score_not_clinically_calibrated_probability"
BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = BACKEND_ROOT / "ml" / "models" / "intellitriage_sparse_symptom_model.joblib"
MODEL_PATH = Path(os.getenv("INTELLITRIAGE_SPARSE_MODEL_PATH", str(DEFAULT_MODEL_PATH)))


def normalize_term(value: Any) -> str:
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(value or ""))
    text = text.replace("_", " ").replace("-", " ")
    return " ".join(text.strip().casefold().split())


@lru_cache(maxsize=1)
def _load_artifact() -> dict[str, Any]:
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Sparse symptom model not found: {MODEL_PATH}")
    artifact = joblib.load(MODEL_PATH)
    required = {
        "model", "vectorizer", "model_version", "feature_schema_version",
        "symptom_features", "class_labels", "research_only",
    }
    missing = required.difference(artifact.keys())
    if missing:
        raise ValueError(f"Sparse symptom artifact is missing: {sorted(missing)}")
    if artifact["model_version"] != MODEL_VERSION:
        raise ValueError("Sparse symptom model version does not match the service.")
    if artifact["feature_schema_version"] != FEATURE_SCHEMA_VERSION:
        raise ValueError("Sparse symptom feature schema version does not match the service.")
    if artifact["research_only"] is not True:
        raise ValueError("Only a research-only sparse symptom artifact can be loaded.")
    if not hasattr(artifact["model"], "predict_proba"):
        raise TypeError("Sparse symptom model does not support ranked output.")
    return artifact


def get_sparse_model_metadata() -> dict[str, Any]:
    artifact = _load_artifact()
    return {
        "model_version": artifact["model_version"],
        "feature_schema_version": artifact["feature_schema_version"],
        "dataset_name": artifact.get("dataset_name", "SymbiPredict"),
        "symptom_feature_count": len(artifact["symptom_features"]),
        "disease_class_count": len(artifact["class_labels"]),
        "mode": "RESEARCH_ONLY",
        "score_type": SCORE_TYPE,
    }


def predict_from_symptoms(chief_complaint: str | None, symptom_names: list[str]) -> dict[str, Any]:
    """Predict from reported symptom names only; unreported symptoms stay unknown.

    The current SymbiPredict source has no vital-sign or free-text description
    training fields. Vital signs should be shown as separate clinical context,
    not appended as invented model features.
    """
    if not isinstance(symptom_names, list):
        raise ValueError("symptom_names must be a list of strings.")
    cleaned = [normalize_term(name) for name in symptom_names if normalize_term(name)]
    complaint = normalize_term(chief_complaint)

    artifact = _load_artifact()
    feature_terms = {normalize_term(name) for name in artifact["symptom_features"]}
    observed_terms = []
    unmatched_terms = []
    for name in cleaned:
        if name in feature_terms:
            observed_terms.append(name)
        else:
            unmatched_terms.append(name)

    if complaint:
        if complaint in feature_terms and complaint not in observed_terms:
            observed_terms.insert(0, complaint)
        elif complaint not in feature_terms and complaint not in unmatched_terms:
            unmatched_terms.insert(0, complaint)

    observed_terms = list(dict.fromkeys(observed_terms))
    if not observed_terms:
        raise ValueError(
            "No recorded symptom exactly matches the model's supported symptom vocabulary. "
            "Record at least one mapped symptom in the existing Symptom Assessment form."
        )

    document = " ".join(observed_terms)
    vector = artifact["vectorizer"].transform([document])
    if vector.nnz == 0:
        raise ValueError("The recorded symptoms do not contain terms recognized by this model.")

    probabilities = artifact["model"].predict_proba(vector)[0]
    classes = artifact["model"].classes_
    ranked = sorted(zip(classes, probabilities), key=lambda item: float(item[1]), reverse=True)[:3]

    return {
        "model_version": artifact["model_version"],
        "feature_schema_version": artifact["feature_schema_version"],
        "mode": "RESEARCH_ONLY",
        "score_type": SCORE_TYPE,
        "recognized_symptoms": observed_terms,
        "unmapped_symptoms": unmatched_terms,
        "input_symptom_count": len(observed_terms),
        "prediction_output": [
            {"condition": str(label), "model_score": round(float(score), 6)}
            for label, score in ranked
        ],
        "notice": (
            "Research demonstration only. These are disease candidates, not diagnoses. "
            "Scores are not calibrated probabilities and must not determine triage urgency, treatment, or disposition."
        ),
        "limitations": [
            "This model uses mapped symptom names only.",
            "Symptom descriptions and vital signs are displayed to clinicians but are not inputs to this model version.",
            "Symptoms not recorded are treated as unknown, not absent.",
        ],
    }
