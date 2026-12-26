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


def get_supported_disease_labels() -> list[str]:
    """Return the complete, unique disease-label vocabulary of the active model."""
    labels = _load_artifact().get("class_labels", [])
    return sorted(
        {str(label).strip() for label in labels if str(label).strip()},
        key=str.casefold,
    )


def get_supported_symptom_names() -> list[str]:
    """Return the active model's source vocabulary for explicit UI selection."""
    features = _load_artifact().get("symptom_features", [])
    return sorted(
        {str(name).strip() for name in features if str(name).strip()},
        key=str.casefold,
    )


def _top_class_feature_contributions(
    artifact: dict[str, Any],
    vector: Any,
    class_label: str,
    limit: int = 3,
) -> tuple[list[str], list[str]]:
    """Return the strongest active TF-IDF feature contributions for one class.

    Logistic Regression's class decision score is a linear combination of
    active TF-IDF features plus an intercept. This function exposes the
    largest positive and negative terms for that class.

    These are model-score contributions, not clinical explanations,
    causal findings, or calibrated probabilities. If an artifact does not
    expose the expected multiclass coefficient shape, return empty lists
    rather than changing or blocking the prediction.
    """
    model = artifact.get("model")
    vectorizer = artifact.get("vectorizer")
    coefficients = getattr(model, "coef_", None)
    classes = list(getattr(model, "classes_", []))

    if coefficients is None or not classes:
        return [], []

    try:
        class_index = next(
            index
            for index, candidate in enumerate(classes)
            if str(candidate) == str(class_label)
        )
    except StopIteration:
        return [], []

    # The current supported artifact is a multiclass Logistic Regression
    # model with one coefficient row per disease class.
    if len(coefficients) != len(classes):
        return [], []

    get_feature_names = getattr(vectorizer, "get_feature_names_out", None)
    if not callable(get_feature_names):
        return [], []

    try:
        feature_names = get_feature_names()
        sparse_row = vector.tocsr()
        coefficient_row = coefficients[class_index]
    except (AttributeError, IndexError, TypeError, ValueError):
        return [], []

    positive = []
    negative = []

    for feature_index, tfidf_value in zip(sparse_row.indices, sparse_row.data):
        index = int(feature_index)
        if index < 0 or index >= len(feature_names):
            continue

        contribution = float(coefficient_row[index]) * float(tfidf_value)
        if contribution > 0:
            positive.append((str(feature_names[index]), contribution))
        elif contribution < 0:
            negative.append((str(feature_names[index]), contribution))

    positive.sort(key=lambda item: item[1], reverse=True)
    negative.sort(key=lambda item: item[1])

    safe_limit = max(1, min(int(limit), 10))
    return (
        [feature for feature, _ in positive[:safe_limit]],
        [feature for feature, _ in negative[:safe_limit]],
    )


def predict_from_symptoms(chief_complaint: str | None, symptom_names: list[str]) -> dict[str, Any]:
    """Predict from reported symptom names only; unreported symptoms stay unknown.

    The current SymbiPredict source has no vital-sign or free-text description
    training fields. Vital signs should be shown as separate clinical context,
    not appended as invented model features.
    """
    if not isinstance(symptom_names, list):
        raise ValueError("symptom_names must be a list of strings.")
    # The existing form permits a nurse to enter several reported terms in
    # one free-text symptom record (for example, "cough, headache"). Treat
    # comma/semicolon-separated pieces as independent candidates, then require
    # an exact normalized vocabulary match for each piece. Keep the original
    # database record unchanged for the prediction snapshot and audit trail.
    cleaned = []
    for raw_name in symptom_names:
        if not isinstance(raw_name, str):
            continue
        cleaned.extend(
            term
            for part in re.split(r"[,;]", raw_name)
            if (term := normalize_term(part))
        )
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

    # A matching chief complaint cannot stand in for a symptom record. Keep
    # this guard before adding the complaint so empty/unsupported symptom
    # collections never become a valid model request by accident.
    if not observed_terms:
        raise ValueError(
            "No recorded symptom exactly matches the model's supported symptom vocabulary. "
            "Record at least one mapped symptom in the existing Symptom Assessment form."
        )

    if complaint:
        if complaint in feature_terms and complaint not in observed_terms:
            observed_terms.insert(0, complaint)
        elif complaint not in feature_terms and complaint not in unmatched_terms:
            unmatched_terms.insert(0, complaint)

    observed_terms = list(dict.fromkeys(observed_terms))
    document = " ".join(observed_terms)
    vector = artifact["vectorizer"].transform([document])
    if vector.nnz == 0:
        raise ValueError("The recorded symptoms do not contain terms recognized by this model.")

    probabilities = artifact["model"].predict_proba(vector)[0]
    classes = artifact["model"].classes_
    ranked = sorted(zip(classes, probabilities), key=lambda item: float(item[1]), reverse=True)[:3]

    # Keep the existing candidate order and model scores. Explanations are
    # added from the active TF-IDF features and the trained class coefficients.
    prediction_output = []
    for label, score in ranked:
        supporting_features, opposing_features = _top_class_feature_contributions(
            artifact,
            vector,
            str(label),
        )
        prediction_output.append({
            "condition": str(label),
            "model_score": round(float(score), 6),
            "supporting_features": supporting_features,
            "opposing_features": opposing_features,
        })

    return {
        "model_version": artifact["model_version"],
        "feature_schema_version": artifact["feature_schema_version"],
        "mode": "RESEARCH_ONLY",
        "score_type": SCORE_TYPE,
        "recognized_symptoms": observed_terms,
        "unmapped_symptoms": unmatched_terms,
        "input_symptom_count": len(observed_terms),
        "prediction_output": prediction_output,
        "explanation_method": "active_tfidf_logistic_regression_class_score_contributions",
        "explanation_notice": (
            "Supporting and opposing features are learned contributions to each "
            "candidate's internal linear class score. They are not clinical "
            "reasoning, causal evidence, diagnoses, or calibrated probabilities."
        ),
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
