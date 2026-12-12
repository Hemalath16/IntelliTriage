"""Train a research-only symptom-text classifier from SymbiPredict.

The application stores only symptoms actually reported for a patient visit.
This model therefore consumes a variable-length list of known symptom names,
not a fabricated complete 131-column binary vector.

Clinical limitation: the source dataset has symptom-presence vectors and
Prognosis labels; it has no chief-complaint text, symptom descriptions,
severity, duration, vital signs, or doctor-confirmed diagnoses. This model is
research-only and must not make diagnosis, treatment, or triage decisions.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import StratifiedKFold

MODEL_VERSION = "intellitriage-symbipredict-sparse-symptoms-v1"
SCHEMA_VERSION = "symbipredict-sparse-symptom-schema-v1"
TARGET_COLUMN = "Prognosis"
EXPECTED_SYMPTOM_SOURCE = "visit_symptoms_or_clinical_observations"


def normalize_term(value: str) -> str:
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(value))
    text = text.replace("_", " ").replace("-", " ")
    return " ".join(text.strip().casefold().split())


def build_document(row: pd.Series, feature_columns: list[str]) -> str:
    terms = [normalize_term(column) for column in feature_columns if int(row[column]) == 1]
    return " ".join(terms)


def top_k_accuracy(y_true: list[str], probabilities: np.ndarray, classes: np.ndarray, k: int = 3) -> float:
    class_names = np.asarray(classes, dtype=object)
    hits = []
    for label, row in zip(y_true, probabilities):
        top_indices = np.argsort(row)[::-1][:k]
        top_labels = class_names[top_indices]
        hits.append(label in top_labels)
    return float(np.mean(hits)) if hits else 0.0


def make_vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b[\w]+\b",
        ngram_range=(1, 2),
        min_df=1,
        sublinear_tf=True,
    )


def make_classifier() -> LogisticRegression:
    return LogisticRegression(
        max_iter=5000,
        class_weight="balanced",
        C=2.0,
        random_state=42,
    )


def load_training_data(dataset_path: Path, schema_path: Path):
    frame = pd.read_csv(dataset_path)
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    entries = schema.get("input_features")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Feature schema input_features is missing or empty.")

    symptom_features = [
        item["dataset_column"]
        for item in entries
        if item.get("input_source") == EXPECTED_SYMPTOM_SOURCE
    ]
    history_features = [
        item["dataset_column"]
        for item in entries
        if item.get("input_source") != EXPECTED_SYMPTOM_SOURCE
    ]

    if TARGET_COLUMN not in frame.columns:
        raise ValueError(f"Dataset target column {TARGET_COLUMN!r} is missing.")

    missing = sorted(set(symptom_features) - set(frame.columns))
    if missing:
        raise ValueError(f"Dataset is missing symptom features: {missing[:20]}")

    if len(symptom_features) < 10:
        raise ValueError("Too few symptom features were found in the schema.")

    for column in symptom_features:
        values = set(frame[column].dropna().unique().tolist())
        if not values.issubset({0, 1, 0.0, 1.0}):
            raise ValueError(f"Feature {column!r} contains non-binary values: {values}")

    # Group equal symptom vectors first. If two different disease labels share
    # an identical symptom-only vector, the input cannot distinguish them.
    group_cols = symptom_features + [TARGET_COLUMN]
    grouped = (
        frame.groupby(group_cols, dropna=False)
        .size()
        .reset_index(name="sample_weight")
    )

    profile_label_counts = grouped.groupby(symptom_features, dropna=False)[TARGET_COLUMN].nunique()
    ambiguous = int((profile_label_counts > 1).sum())
    if ambiguous:
        raise ValueError(
            f"{ambiguous} symptom-only profiles map to multiple Prognosis labels. "
            "A symptom-only model cannot safely distinguish these profiles."
        )

    y = grouped[TARGET_COLUMN].astype(str).tolist()
    docs = [build_document(row, symptom_features) for _, row in grouped.iterrows()]
    if any(not doc.strip() for doc in docs):
        raise ValueError("At least one training record has no present symptom terms.")

    weights = grouped["sample_weight"].astype(float).to_numpy()
    return frame, grouped, symptom_features, history_features, docs, y, weights


def evaluate_grouped_profiles(docs: list[str], labels: list[str], weights: np.ndarray) -> dict[str, Any]:
    counts = Counter(labels)
    min_class_count = min(counts.values())
    n_splits = min(5, min_class_count)
    if n_splits < 3:
        raise ValueError(
            "At least three distinct symptom profiles per disease are needed "
            "for this internal grouped evaluation."
        )

    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    labels_array = np.asarray(labels, dtype=object)
    full_predictions: list[str] = []
    full_truth: list[str] = []
    full_top3: list[bool] = []
    sparse_scores: dict[str, list[tuple[float, float]]] = {
        "0.75": [], "0.50": [], "0.35": [],
    }
    drop_seeds = [11, 23, 37, 51, 79]

    for train_idx, test_idx in cv.split(np.asarray(docs), labels_array):
        vectorizer = make_vectorizer()
        x_train = vectorizer.fit_transform([docs[i] for i in train_idx])
        x_test_full = vectorizer.transform([docs[i] for i in test_idx])

        model = make_classifier()
        model.fit(x_train, labels_array[train_idx], sample_weight=weights[train_idx])

        full_probs = model.predict_proba(x_test_full)
        full_predictions.extend(model.classes_[np.argmax(full_probs, axis=1)].tolist())
        full_truth.extend(labels_array[test_idx].tolist())
        for label, row in zip(labels_array[test_idx], full_probs):
            top_labels = model.classes_[np.argsort(row)[::-1][:3]]
            full_top3.append(label in top_labels)

        # Stress test: randomly retain only a proportion of positive symptom
        # terms in each held-out profile. This is a simulated omission test,
        # not an external or clinical validation study.
        for retention_text, retention in [("0.75", 0.75), ("0.50", 0.50), ("0.35", 0.35)]:
            for seed in drop_seeds:
                rng = np.random.default_rng(seed)
                masked_docs = []
                for index in test_idx:
                    words = docs[index].split()
                    kept = [word for word in words if rng.random() < retention]
                    # If masking removes every term, keep one known positive
                    # term so the test represents a sparse but non-empty intake.
                    if not kept and words:
                        kept = [words[int(rng.integers(0, len(words)))]]
                    masked_docs.append(" ".join(kept))
                x_masked = vectorizer.transform(masked_docs)
                masked_probs = model.predict_proba(x_masked)
                masked_pred = model.classes_[np.argmax(masked_probs, axis=1)]
                acc = accuracy_score(labels_array[test_idx], masked_pred)
                top3 = top_k_accuracy(labels_array[test_idx].tolist(), masked_probs, model.classes_, 3)
                sparse_scores[retention_text].append((float(acc), float(top3)))

    report = {
        "model_version": MODEL_VERSION,
        "feature_schema_version": SCHEMA_VERSION,
        "mode": "RESEARCH_ONLY",
        "dataset_name": "SymbiPredict",
        "target_column": TARGET_COLUMN,
        "symptom_feature_count": None,
        "excluded_history_feature_count": None,
        "dataset_rows": None,
        "unique_symptom_profiles": len(docs),
        "disease_class_count": len(set(labels)),
        "grouped_validation": {
            "method": f"StratifiedKFold on unique symptom profiles ({n_splits} folds)",
            "random_state": 42,
            "accuracy": round(float(accuracy_score(full_truth, full_predictions)), 4),
            "top3_accuracy": round(float(np.mean(full_top3)), 4),
        },
        "simulated_symptom_omission_stress_test": {
            retention: {
                "mean_accuracy": round(float(np.mean([item[0] for item in values])), 4),
                "mean_top3_accuracy": round(float(np.mean([item[1] for item in values])), 4),
                "repeats": len(drop_seeds),
                "warning": "Simulated symptom omission only; not external or clinical validation.",
            }
            for retention, values in sparse_scores.items()
        },
        "limitations": [
            "The inspected SymbiPredict source contains 4,961 rows but only a small number of unique symptom profiles.",
            "This model uses symptom names only; the source dataset contains no vital-sign measurements or free-text clinical descriptions.",
            "Five medical-history/context features are excluded because the current patient_symptoms table does not capture them as symptom rows.",
            "The reported results are internal dataset and simulated omission checks, not estimates of real-world or clinical performance.",
            "Model scores are not calibrated probabilities and outputs must not determine diagnosis, treatment, urgency, or patient disposition.",
        ],
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the IntelliTriage sparse symptom research model.")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    dataset_path = Path(args.dataset).resolve()
    schema_path = Path(args.schema).resolve()
    model_path = Path(args.output).resolve()
    report_path = Path(args.report).resolve()

    frame, grouped, symptom_features, history_features, docs, labels, weights = load_training_data(
        dataset_path, schema_path
    )

    report = evaluate_grouped_profiles(docs, labels, weights)
    report["symptom_feature_count"] = len(symptom_features)
    report["excluded_history_feature_count"] = len(history_features)
    report["excluded_history_features"] = history_features
    report["dataset_rows"] = int(len(frame))
    report["unique_symptom_profiles"] = int(len(grouped))

    vectorizer = make_vectorizer()
    x_all = vectorizer.fit_transform(docs)
    model = make_classifier()
    model.fit(x_all, np.asarray(labels, dtype=object), sample_weight=weights)

    artifact = {
        "model": model,
        "vectorizer": vectorizer,
        "model_version": MODEL_VERSION,
        "feature_schema_version": SCHEMA_VERSION,
        "dataset_name": "SymbiPredict",
        "target_column": TARGET_COLUMN,
        "symptom_features": symptom_features,
        "excluded_history_features": history_features,
        "class_labels": model.classes_.tolist(),
        "research_only": True,
        "input_mode": "variable_length_list_of_reported_symptom_names",
        "score_type": "logistic_regression_score_not_clinically_calibrated_probability",
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path, compress=3)
    report["model_artifact"] = str(model_path)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": "trained",
        "model_version": MODEL_VERSION,
        "feature_schema_version": SCHEMA_VERSION,
        "symptom_feature_count": len(symptom_features),
        "excluded_history_feature_count": len(history_features),
        "unique_symptom_profiles": len(grouped),
        "disease_classes": len(model.classes_),
        "model_path": str(model_path),
        "report_path": str(report_path),
        "validation": report["grouped_validation"],
        "omission_stress_test": report["simulated_symptom_omission_stress_test"],
        "mode": "RESEARCH_ONLY",
    }, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"TRAINING FAILED: {exc}") from exc
