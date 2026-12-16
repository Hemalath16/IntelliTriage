#!/usr/bin/env python3
"""
IntelliTriage offline model benchmark for the existing sparse symptom pipeline.

Compares candidate classifiers using the same symptom-only TF-IDF inputs and
profile-grouped cross-validation. Repeated identical symptom profiles are
collapsed before splitting to prevent identical profiles appearing in both
train and test folds.

No production model artifact is overwritten or created. The script writes
only a JSON comparison report. This is research evaluation, not clinical
validation or a diagnosis system.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression


TARGET_COLUMN = "Prognosis"
EXPECTED_INPUT_SOURCE = "visit_symptoms_or_clinical_observations"
REPORT_MARKER = "intellitriage_sparse_symptom_model_comparison_v1"


def make_vectorizer() -> TfidfVectorizer:
    # This matches the representation used by the current deployed baseline.
    return TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b[\w]+\b",
        ngram_range=(1, 2),
        min_df=1,
        sublinear_tf=True,
    )


def normalize_document_term(value: str) -> str:
    import re

    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(value))
    text = text.replace("_", " ").replace("-", " ")
    return " ".join(text.strip().casefold().split())


def load_grouped_data(dataset_path: Path, schema_path: Path):
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")
    if not schema_path.is_file():
        raise FileNotFoundError(f"Feature schema not found: {schema_path}")

    frame = pd.read_csv(dataset_path)
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    if TARGET_COLUMN not in frame.columns:
        raise ValueError(f"Dataset is missing target column {TARGET_COLUMN!r}")

    inputs = schema.get("input_features")
    if not isinstance(inputs, list) or not inputs:
        raise ValueError("Feature schema input_features is missing or empty.")

    symptom_features = [
        item["dataset_column"]
        for item in inputs
        if item.get("input_source") == EXPECTED_INPUT_SOURCE
    ]
    excluded_context_features = [
        item["dataset_column"]
        for item in inputs
        if item.get("input_source") != EXPECTED_INPUT_SOURCE
    ]

    if not symptom_features:
        raise ValueError("No supported symptom features were found in the schema.")

    missing = sorted(set(symptom_features) - set(frame.columns))
    if missing:
        raise ValueError(f"Dataset is missing symptom columns: {missing[:20]}")

    if frame[TARGET_COLUMN].isna().any():
        raise ValueError("The target column contains missing disease labels.")

    for column in symptom_features:
        values = set(frame[column].dropna().unique().tolist())
        if not values.issubset({0, 1, 0.0, 1.0}):
            raise ValueError(
                f"Symptom feature {column!r} contains non-binary values: {values}"
            )
        if frame[column].isna().any():
            raise ValueError(
                f"Symptom feature {column!r} contains missing values; review the dataset first."
            )

    # Collapse repeated symptom-only profiles. Keep their original frequency
    # as a training sample weight, but do not let duplicate profiles leak
    # between training and validation.
    grouped = (
        frame.groupby(symptom_features + [TARGET_COLUMN], dropna=False)
        .size()
        .reset_index(name="sample_weight")
    )

    label_counts_by_profile = grouped.groupby(
        symptom_features, dropna=False
    )[TARGET_COLUMN].nunique()
    ambiguous_count = int((label_counts_by_profile > 1).sum())
    if ambiguous_count:
        raise ValueError(
            f"{ambiguous_count} symptom-only profiles map to multiple disease labels. "
            "Do not train a symptom-only model until these ambiguous records are reviewed."
        )

    labels = grouped[TARGET_COLUMN].astype(str).to_numpy(dtype=object)
    documents = [
        " ".join(
            normalize_document_term(column)
            for column in symptom_features
            if int(row[column]) == 1
        )
        for _, row in grouped.iterrows()
    ]
    if any(not document for document in documents):
        raise ValueError("At least one grouped record has no present symptom features.")

    weights = grouped["sample_weight"].astype(float).to_numpy()
    class_profile_counts = Counter(labels)
    class_row_counts = frame[TARGET_COLUMN].astype(str).value_counts().to_dict()

    stats = {
        "dataset_file": str(dataset_path),
        "schema_file": str(schema_path),
        "dataset_rows": int(len(frame)),
        "symptom_feature_count_used": len(symptom_features),
        "context_history_feature_count_excluded": len(excluded_context_features),
        "excluded_context_history_features": excluded_context_features,
        "unique_symptom_profiles": int(len(grouped)),
        "duplicate_rows_collapsed_for_validation": int(len(frame) - len(grouped)),
        "ambiguous_symptom_profiles": ambiguous_count,
        "disease_class_count": int(len(class_profile_counts)),
        "rows_per_class_min": int(min(class_row_counts.values())),
        "rows_per_class_max": int(max(class_row_counts.values())),
        "unique_profiles_per_class_min": int(min(class_profile_counts.values())),
        "unique_profiles_per_class_max": int(max(class_profile_counts.values())),
        "class_distribution_rows": {
            str(key): int(value)
            for key, value in sorted(class_row_counts.items())
        },
        "class_distribution_unique_profiles": {
            str(key): int(value)
            for key, value in sorted(class_profile_counts.items())
        },
    }
    return documents, labels, weights, stats


def build_candidates() -> dict[str, Any]:
    """
    Keep current Logistic Regression settings as the explicit baseline.
    Other candidates use row-frequency sample weights so repeated source rows
    retain their original influence on training.
    """
    return {
        "current_logistic_regression_baseline": LogisticRegression(
            max_iter=5000,
            class_weight="balanced",
            C=2.0,
            random_state=42,
        ),
        "logistic_regression_row_weighted": LogisticRegression(
            max_iter=5000,
            C=2.0,
            random_state=42,
        ),
        "multinomial_naive_bayes": MultinomialNB(alpha=0.1),
        "complement_naive_bayes": ComplementNB(alpha=0.1),
        "linear_svc": LinearSVC(
            C=1.0,
            max_iter=20000,
            random_state=42,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300,
            max_features="sqrt",
            min_samples_leaf=1,
            random_state=42,
            n_jobs=-1,
        ),
    }


def score_matrix(estimator, x_values) -> np.ndarray:
    if hasattr(estimator, "predict_proba"):
        scores = estimator.predict_proba(x_values)
    elif hasattr(estimator, "decision_function"):
        scores = estimator.decision_function(x_values)
    else:
        raise TypeError(
            f"{type(estimator).__name__} supports neither predict_proba nor decision_function."
        )

    scores = np.asarray(scores)
    if scores.ndim != 2:
        raise ValueError(
            f"Expected a 2D multiclass score matrix; received shape {scores.shape}."
        )
    return scores


def metrics_for_repeat(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    top3_hits: np.ndarray,
    labels: np.ndarray,
) -> dict[str, Any]:
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=labels,
        zero_division=0,
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_precision": float(np.mean(precision)),
        "macro_recall": float(np.mean(recall)),
        "macro_f1": float(np.mean(f1)),
        "top1_accuracy": float(accuracy_score(y_true, y_pred)),
        "top3_accuracy": float(np.mean(top3_hits)),
        "per_class": {
            str(label): {
                "precision": float(precision[index]),
                "recall": float(recall[index]),
                "f1": float(f1[index]),
                "support_unique_profiles": int(support[index]),
            }
            for index, label in enumerate(labels)
        },
    }


def mean_and_std(values: list[float]) -> dict[str, float]:
    return {
        "mean": float(np.mean(values)),
        "std": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
    }


def run_benchmark(
    documents: list[str],
    labels: np.ndarray,
    weights: np.ndarray,
    folds_requested: int,
    repeats: int,
) -> dict[str, Any]:
    class_counts = Counter(labels)
    minimum_profiles = min(class_counts.values())
    n_splits = min(folds_requested, minimum_profiles)
    if n_splits < 3:
        raise ValueError(
            "At least three unique symptom profiles per disease are required "
            "for stratified grouped validation."
        )

    label_catalogue = np.asarray(sorted(class_counts.keys()), dtype=object)
    candidates = build_candidates()
    splitter = RepeatedStratifiedKFold(
        n_splits=n_splits,
        n_repeats=repeats,
        random_state=42,
    )

    # Store out-of-fold predictions for each repeat. Every distinct profile
    # appears in one held-out fold per repeat.
    results: dict[str, list[dict[str, list[Any]]]] = {
        name: [
            {"truth": [], "prediction": [], "top3": []}
            for _ in range(repeats)
        ]
        for name in candidates
    }

    split_index = 0
    for train_indices, test_indices in splitter.split(
        np.asarray(documents, dtype=object), labels
    ):
        repeat_index = split_index // n_splits
        split_index += 1

        vectorizer = make_vectorizer()
        x_train = vectorizer.fit_transform([documents[i] for i in train_indices])
        x_test = vectorizer.transform([documents[i] for i in test_indices])
        y_train = labels[train_indices]
        y_test = labels[test_indices]
        train_weights = weights[train_indices]

        for name, template in candidates.items():
            estimator = clone(template)
            estimator.fit(
                x_train,
                y_train,
                sample_weight=train_weights,
            )

            score_values = score_matrix(estimator, x_test)
            classes = np.asarray(estimator.classes_, dtype=object)

            if score_values.shape[1] != len(classes):
                raise ValueError(
                    f"Score/class mismatch for {name}: "
                    f"{score_values.shape[1]} scores vs {len(classes)} classes."
                )

            predicted = classes[np.argmax(score_values, axis=1)]
            top_indices = np.argsort(score_values, axis=1)[:, -3:][:, ::-1]
            top_labels = classes[top_indices]
            top3 = np.asarray([
                truth in candidate_labels
                for truth, candidate_labels in zip(y_test, top_labels)
            ], dtype=bool)

            bucket = results[name][repeat_index]
            bucket["truth"].extend(y_test.tolist())
            bucket["prediction"].extend(predicted.tolist())
            bucket["top3"].extend(top3.tolist())

    summary = {}
    for name, repeat_buckets in results.items():
        repeat_reports = []
        for bucket in repeat_buckets:
            repeat_reports.append(
                metrics_for_repeat(
                    np.asarray(bucket["truth"], dtype=object),
                    np.asarray(bucket["prediction"], dtype=object),
                    np.asarray(bucket["top3"], dtype=bool),
                    label_catalogue,
                )
            )

        metric_names = [
            "accuracy",
            "balanced_accuracy",
            "macro_precision",
            "macro_recall",
            "macro_f1",
            "top1_accuracy",
            "top3_accuracy",
        ]
        summary[name] = {
            metric: mean_and_std([report[metric] for report in repeat_reports])
            for metric in metric_names
        }
        summary[name]["per_class_mean"] = {
            str(label): {
                metric: float(np.mean([
                    report["per_class"][str(label)][metric]
                    for report in repeat_reports
                ]))
                for metric in ["precision", "recall", "f1"]
            }
            for label in label_catalogue
        }

    ranking = sorted(
        summary,
        key=lambda name: (
            summary[name]["macro_f1"]["mean"],
            summary[name]["top3_accuracy"]["mean"],
            summary[name]["balanced_accuracy"]["mean"],
        ),
        reverse=True,
    )

    return {
        "cross_validation": {
            "method": "RepeatedStratifiedKFold over unique symptom-only profiles",
            "folds_per_repeat": n_splits,
            "repeats": repeats,
            "random_state": 42,
            "primary_selection_metric": "macro_f1",
            "secondary_selection_metrics": [
                "top3_accuracy",
                "balanced_accuracy",
            ],
            "sample_weight": (
                "Original row frequency of each unique profile is used during fitting; "
                "held-out metrics are computed once per unique profile."
            ),
        },
        "candidate_results": summary,
        "candidate_ranking": ranking,
        "candidate_leader_not_approved_for_deployment": ranking[0] if ranking else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compare research-only classifiers for IntelliTriage using the "
            "existing symptom-only input schema."
        )
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("ml/data/symbipredict_2022.csv"),
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=Path("ml/disease_feature_schema.json"),
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()

    if args.folds < 3 or args.repeats < 1:
        raise ValueError("--folds must be at least 3 and --repeats at least 1.")

    dataset_path = args.dataset.expanduser().resolve()
    schema_path = args.schema.expanduser().resolve()

    documents, labels, weights, dataset_stats = load_grouped_data(
        dataset_path, schema_path
    )
    benchmark = run_benchmark(
        documents,
        labels,
        weights,
        folds_requested=args.folds,
        repeats=args.repeats,
    )

    model_dir = Path("ml/models")
    model_dir.mkdir(parents=True, exist_ok=True)
    if args.report:
        report_path = args.report.expanduser().resolve()
    else:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report_path = (
            Path("ml/models")
            / f"sparse_model_comparison_{timestamp}.json"
        ).resolve()

    report = {
        "report_type": REPORT_MARKER,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "RESEARCH_ONLY",
        "dataset": dataset_stats,
        "benchmark": benchmark,
        "limitations": [
            "The dataset contains 41 labels and is not a comprehensive catalogue of all diseases.",
            "Only symptom-name features supported by the existing application schema are used.",
            "Five non-symptom history/context fields in the source schema are excluded by the current application input design.",
            "Repeated identical symptom-only profiles are collapsed before splitting; original row frequency is retained as a training weight.",
            "This is internal dataset validation only. It does not establish real-world clinical accuracy or safety.",
            "The benchmark does not include independent hospital data or external prospective validation.",
            "No model artifact is saved, no live model is overwritten, and no clinical approval status is changed.",
        ],
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\nINTELLITRIAGE OFFLINE MODEL COMPARISON")
    print("=" * 48)
    print(f"Rows: {dataset_stats['dataset_rows']}")
    print(f"Symptom features used: {dataset_stats['symptom_feature_count_used']}")
    print(f"Context/history features excluded: {dataset_stats['context_history_feature_count_excluded']}")
    print(f"Unique symptom-only profiles: {dataset_stats['unique_symptom_profiles']}")
    print(f"Disease classes: {dataset_stats['disease_class_count']}")
    print(
        "Validation: "
        f"{benchmark['cross_validation']['folds_per_repeat']} folds x "
        f"{benchmark['cross_validation']['repeats']} repeats"
    )
    print("\nCANDIDATE RESULTS (mean Â± standard deviation)")
    for rank, name in enumerate(benchmark["candidate_ranking"], start=1):
        result = benchmark["candidate_results"][name]
        print(
            f"{rank}. {name}: "
            f"macro-F1={result['macro_f1']['mean']:.4f} Â± {result['macro_f1']['std']:.4f}, "
            f"top-3={result['top3_accuracy']['mean']:.4f} Â± {result['top3_accuracy']['std']:.4f}, "
            f"balanced-accuracy={result['balanced_accuracy']['mean']:.4f} Â± {result['balanced_accuracy']['std']:.4f}"
        )

    print("\nPer-disease recall for the leading candidate:")
    leader = benchmark["candidate_leader_not_approved_for_deployment"]
    for disease, metrics in benchmark["candidate_results"][leader]["per_class_mean"].items():
        print(f"  {disease}: recall={metrics['recall']:.3f}, F1={metrics['f1']:.3f}")

    print("\nReport saved to:")
    print(report_path)
    print("\nNo production model was changed. The leading candidate is not approved for deployment.")
    print(
        "Interpret these results as internal research benchmarking only; "
        "external clinical validation is still required."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"MODEL COMPARISON FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
