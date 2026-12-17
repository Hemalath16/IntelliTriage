#!/usr/bin/env python3
"""Train a separate offline candidate from reviewed doctor feedback exports.

This script never changes the live SymbiPredict model. It refuses to train until
confirmed diagnoses have an approved canonical mapping and enough distinct patient
groups exist per class for StratifiedGroupKFold evaluation.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix, f1_score, log_loss, precision_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.base import clone

ML_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = ML_ROOT.parent
MAPPING_PATH = ML_ROOT / "data" / "feedback_learning" / "feedback_diagnosis_mapping_review.csv"
MODEL_SOURCE = ML_ROOT / "models" / "intellitriage_sparse_symptom_model.joblib"
OUTPUT_DIR = ML_ROOT / "models" / "feedback_candidate"
REPORT_DIR = ML_ROOT / "reports" / "feedback_candidate"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_mapping(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise FileNotFoundError(f"Diagnosis mapping review file not found: {path}")
    mapping: dict[str, str] = {}
    for number, row in enumerate(read_csv(path), start=2):
        key = (row.get("confirmed_diagnosis_key") or "").strip().casefold()
        status = (row.get("review_status") or "").strip().lower()
        if status != "approved_for_research":
            continue
        required = ["canonical_disease_id", "canonical_disease_name", "mapping_source_reference", "reviewed_by", "reviewed_at"]
        missing = [field for field in required if not (row.get(field) or "").strip()]
        if not key or missing:
            raise ValueError(f"Mapping CSV row {number}: approved row is incomplete (missing {missing})")
        if key in mapping:
            raise ValueError(f"Mapping CSV row {number}: duplicate confirmed_diagnosis_key {key!r}")
        mapping[key] = row["canonical_disease_id"].strip()
    return mapping


def top3_hit(y_true: str, probs: np.ndarray, classes: np.ndarray) -> bool:
    ranked = np.argsort(probs)[::-1][: min(3, len(classes))]
    return y_true in {str(classes[i]) for i in ranked}


def ece_top_label(y_true: np.ndarray, y_pred: np.ndarray, confidence: np.ndarray, bins: int = 10) -> float:
    if len(y_true) == 0:
        return float("nan")
    total = len(y_true); result = 0.0
    edges = np.linspace(0.0, 1.0, bins + 1)
    for i in range(bins):
        mask = (confidence >= edges[i]) & (confidence < edges[i + 1] if i < bins - 1 else confidence <= edges[i + 1])
        if np.any(mask):
            result += float(mask.sum() / total) * abs(float(np.mean(y_pred[mask] == y_true[mask])) - float(np.mean(confidence[mask])))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Train a separate feedback-based research candidate; never deploy it automatically.")
    parser.add_argument("--export", type=Path, required=True, help="Version 2 feedback snapshot export CSV")
    parser.add_argument("--mapping", type=Path, default=MAPPING_PATH)
    parser.add_argument("--folds", type=int, default=3)
    parser.add_argument("--min-patients-per-class", type=int, default=3)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.folds < 2 or args.min_patients_per_class < args.folds:
        raise SystemExit("folds must be >=2 and min-patients-per-class must be >= folds")
    if not args.export.is_file():
        raise SystemExit(f"Feedback export not found: {args.export}")
    if not MODEL_SOURCE.is_file():
        raise SystemExit(f"Existing sparse symptom artifact not found: {MODEL_SOURCE}")

    rows = read_csv(args.export)
    if not rows:
        print("FEEDBACK CANDIDATE NOT TRAINED: export contains zero doctor feedback records.")
        print("Register/approve doctors, complete mapping and assignment, record clinician feedback, then rerun.")
        return 0

    mapping = load_mapping(args.mapping)
    eligible = []
    skipped = {"unmapped_confirmed_diagnosis": 0, "missing_patient_group": 0, "missing_recognized_symptoms": 0}
    for row in rows:
        key = (row.get("confirmed_diagnosis_key") or "").strip().casefold()
        label = mapping.get(key)
        group = (row.get("patient_group_id") or "").strip()
        try:
            symptoms = json.loads(row.get("recognized_symptoms_json") or "[]")
        except json.JSONDecodeError:
            symptoms = []
        if not label:
            skipped["unmapped_confirmed_diagnosis"] += 1; continue
        if not group:
            skipped["missing_patient_group"] += 1; continue
        if not isinstance(symptoms, list) or not symptoms:
            skipped["missing_recognized_symptoms"] += 1; continue
        eligible.append({"group": group, "label": label, "symptoms": [str(x) for x in symptoms if str(x).strip()]})

    if not eligible:
        print(json.dumps({"candidate_training": "NOT_READY", "eligible_rows": 0, "skipped": skipped}, indent=2))
        return 0

    group_counts: dict[str, set[str]] = {}
    for row in eligible:
        group_counts.setdefault(row["label"], set()).add(row["group"])
    supported = {label for label, groups in group_counts.items() if len(groups) >= args.min_patients_per_class}
    eligible = [row for row in eligible if row["label"] in supported]
    if len(supported) < 2:
        print(json.dumps({"candidate_training": "NOT_READY", "reason": "Fewer than two canonical disease labels meet the distinct-patient support threshold.", "eligible_rows_after_support_filter": len(eligible), "patient_groups_per_label": {k: len(v) for k, v in group_counts.items()}, "skipped": skipped}, indent=2))
        return 0

    baseline = joblib.load(MODEL_SOURCE)
    vectorizer = baseline.get("vectorizer")
    if vectorizer is None:
        raise ValueError("Baseline artifact has no vectorizer; cannot reproduce the active symptom feature representation.")
    texts = [" ".join(row["symptoms"]) for row in eligible]
    X = vectorizer.transform(texts)
    y = np.asarray([row["label"] for row in eligible], dtype=str)
    groups = np.asarray([row["group"] for row in eligible], dtype=str)
    sample_indices = np.arange(len(eligible))
    labels = sorted(set(y))

    counts = {label: len(set(groups[y == label])) for label in labels}
    if any(v < args.folds for v in counts.values()):
        raise ValueError(f"At least one class lacks {args.folds} distinct patient groups for grouped CV: {counts}")

    split = StratifiedGroupKFold(n_splits=args.folds, shuffle=True, random_state=42)
    models = {
        "logistic_regression": LogisticRegression(max_iter=3000, class_weight="balanced", random_state=42),
        "random_forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced_subsample", random_state=42, n_jobs=-1),
        "extra_trees": ExtraTreesClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced", random_state=42, n_jobs=-1),
    }
    comparison = []
    model_details = {}
    for name, estimator in models.items():
        y_true_all, y_pred_all, probs_all = [], [], []
        top3 = []
        for fold, (train_idx, test_idx) in enumerate(split.split(X, y, groups), start=1):
            overlap = set(groups[train_idx]).intersection(set(groups[test_idx]))
            if overlap:
                raise RuntimeError(f"Patient-group leakage in fold {fold}")
            fit = clone(estimator)
            fit.fit(X[train_idx], y[train_idx])
            missing = set(labels) - set(str(x) for x in fit.classes_)
            if missing:
                raise ValueError(f"Fold {fold} training partition misses classes {sorted(missing)}; collect more reviewed patient groups.")
            probs = fit.predict_proba(X[test_idx])
            classes = np.asarray(fit.classes_).astype(str)
            preds = fit.predict(X[test_idx]).astype(str)
            for j, idx in enumerate(test_idx):
                y_true_all.append(str(y[idx])); y_pred_all.append(str(preds[j])); probs_all.append(probs[j]); top3.append(top3_hit(str(y[idx]), probs[j], classes))
        yt = np.asarray(y_true_all, dtype=str); yp = np.asarray(y_pred_all, dtype=str); pp = np.asarray(probs_all, dtype=float)
        confidence = pp.max(axis=1)
        onehot = np.zeros_like(pp)
        class_to_index = {str(label): i for i, label in enumerate(classes)}
        for i, label in enumerate(yt): onehot[i, class_to_index[label]] = 1.0
        metrics = {
            "accuracy": float(accuracy_score(yt, yp)),
            "balanced_accuracy": float(balanced_accuracy_score(yt, yp)),
            "macro_precision": float(precision_score(yt, yp, labels=labels, average="macro", zero_division=0)),
            "macro_recall": float(recall_score(yt, yp, labels=labels, average="macro", zero_division=0)),
            "macro_f1": float(f1_score(yt, yp, labels=labels, average="macro", zero_division=0)),
            "top3_accuracy": float(np.mean(top3)),
            "multiclass_brier_score": float(np.mean(np.sum((pp - onehot) ** 2, axis=1))),
            "log_loss": float(log_loss(yt, pp, labels=classes)),
            "top_label_ece_10_bins": ece_top_label(yt, yp, confidence, bins=10),
            "calibration_status": "assessment_only_not_calibrated",
            "classification_report": classification_report(yt, yp, labels=labels, output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(yt, yp, labels=labels).tolist(),
            "classes": labels,
        }
        model_details[name] = metrics
        comparison.append({"model_name": name, **{k: metrics[k] for k in ["accuracy", "balanced_accuracy", "macro_precision", "macro_recall", "macro_f1", "top3_accuracy", "multiclass_brier_score", "log_loss", "top_label_ece_10_bins"]}})

    comparison.sort(key=lambda r: (r["macro_f1"], r["balanced_accuracy"], r["top3_accuracy"], r["accuracy"]), reverse=True)
    selected_name = comparison[0]["model_name"]
    selected = clone(models[selected_name]).fit(X, y)
    if OUTPUT_DIR.exists() and (OUTPUT_DIR / "doctor_feedback_candidate.joblib").exists() and not args.force:
        raise FileExistsError("Feedback candidate exists. Use --force to back it up before replacing it.")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True); REPORT_DIR.mkdir(parents=True, exist_ok=True)
    artifact_path = OUTPUT_DIR / "doctor_feedback_candidate.joblib"
    if artifact_path.exists() and args.force:
        backup = artifact_path.with_name(artifact_path.name + ".backup-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        backup.write_bytes(artifact_path.read_bytes())
    metadata = {
        "artifact_type": "offline_doctor_feedback_candidate_only",
        "model_name": selected_name,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "rows_used": int(len(eligible)),
        "distinct_patient_groups": int(len(set(groups))),
        "classes": labels,
        "source_model_version": "intellitriage-symbipredict-sparse-symptoms-v1",
        "feedback_label_source": "doctor_confirmed_diagnosis_after_review",
        "patient_grouped_cv_folds": args.folds,
        "selected_metrics": model_details[selected_name],
        "live_model_modified": False,
        "automatic_deployment": False,
        "clinical_validation_complete": False,
        "approved_for_clinical_use": False,
    }
    joblib.dump({"model": selected, "vectorizer": vectorizer, "metadata": metadata}, artifact_path)
    write_json(REPORT_DIR / "feedback_candidate_training_report.json", {"candidate_training": "COMPLETED_RESEARCH_ONLY", "model_comparison": comparison, "selected_model": selected_name, "metadata": metadata, "skipped_counts": skipped})
    print(f"FEEDBACK CANDIDATE TRAINED: {selected_name}; rows={len(eligible)}; patients={len(set(groups))}; classes={len(labels)}")
    print(f"Artifact: {artifact_path}")
    print("LIVE MODEL: UNCHANGED. Automatic deployment: DISABLED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
