#!/usr/bin/env python3
"""Train a small, research-only MIMIC-IV-ED Demo complaint+vitals pilot.

Input is created by build_multimodal_v2_pilot.py. Targets are namespaced
first-listed ICD code proxies, NOT canonical disease labels or confirmed diagnoses.
This script is for a technical demonstration and feasibility exercise only.
It must never be used for clinical diagnosis, triage urgency, or deployment.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import joblib
    import numpy as np
    import pandas as pd
    import sklearn
    from sklearn.base import clone
    from sklearn.compose import ColumnTransformer
    from sklearn.dummy import DummyClassifier
    from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.impute import MissingIndicator, SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, precision_score, recall_score
    from sklearn.model_selection import StratifiedGroupKFold
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
except ImportError as exc:
    raise SystemExit("Install dependencies first: python -m pip install -r ml/requirements-phase3.txt") from exc

ML_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = ML_ROOT.parent
DATA_DIR = ML_ROOT / "data" / "multimodal_v2" / "pilot"
DEFAULT_DATASET = DATA_DIR / "mimic_iv_ed_v2_coded_proxy_pilot.csv"
MODEL_DIR = ML_ROOT / "models" / "multimodal_v2_pilot"
REPORT_DIR = ML_ROOT / "reports" / "multimodal_v2_pilot"
ARTIFACT = MODEL_DIR / "intellitriage_multimodal_v2_pilot.joblib"
NUMERIC_FEATURES = [
    "heart_rate_bpm", "respiratory_rate_per_min", "oxygen_saturation_percent",
    "systolic_bp_mmhg", "diastolic_bp_mmhg", "pain_score_0_10",
]
REQUIRED = [
    "sample_id", "patient_group_id", "source_encounter_id", "chief_complaint_text",
    "target_code_id", "target_code_system", "target_code", "label_source", "label_status",
    *NUMERIC_FEATURES,
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_pipeline(classifier: Any, use_text: bool, numeric: list[str]) -> Pipeline:
    transformers = []
    if use_text:
        transformers.append((
            "complaint_tfidf",
            TfidfVectorizer(
                lowercase=True,
                strip_accents="unicode",
                ngram_range=(1, 2),
                min_df=1,
                max_features=500,
                sublinear_tf=True,
                token_pattern=r"(?u)\b\w+\b",
            ),
            "chief_complaint_text",
        ))
    if numeric:
        num_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scaler", StandardScaler(with_mean=False)),
        ])
        transformers.append(("vitals", num_pipe, numeric))
        transformers.append(("vitals_missing", MissingIndicator(features="all"), numeric))
    pre = ColumnTransformer(transformers=transformers, remainder="drop", sparse_threshold=0.3)
    return Pipeline([("preprocess", pre), ("classifier", classifier)])


def metrics(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray, classes: list[str]) -> dict[str, float]:
    top_n = min(3, len(classes))
    prob_classes = classes
    top_idx = np.argsort(y_prob, axis=1)[:, ::-1][:, :top_n]
    hits = []
    for i, true in enumerate(y_true):
        predicted_codes = [prob_classes[j] for j in top_idx[i]]
        hits.append(true in predicted_codes)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_precision": float(precision_score(y_true, y_pred, labels=classes, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_true, y_pred, labels=classes, average="macro", zero_division=0)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=classes, average="macro", zero_division=0)),
        "top3_accuracy": float(np.mean(hits)),
    }


def train(args: argparse.Namespace) -> int:
    path = args.dataset.resolve()
    if not path.exists():
        raise FileNotFoundError(f"Pilot dataset missing: {path}. Run build_multimodal_v2_pilot.py first.")
    frame = pd.read_csv(path, dtype={
        "sample_id": "string", "patient_group_id": "string", "source_encounter_id": "string",
        "target_code_id": "string", "target_code": "string", "target_code_system": "string",
    }, keep_default_na=True)
    missing = sorted(set(REQUIRED) - set(frame.columns))
    if missing:
        raise ValueError("Pilot dataset missing columns: " + ", ".join(missing))
    if frame.empty:
        raise ValueError("Pilot dataset is empty.")
    if frame["sample_id"].isna().any() or frame["sample_id"].duplicated().any():
        raise ValueError("sample_id must be nonempty and unique.")
    if frame["patient_group_id"].isna().any() or frame["patient_group_id"].astype(str).str.strip().eq("").any():
        raise ValueError("patient_group_id is required for patient-grouped evaluation.")
    if set(frame["label_source"].dropna().astype(str)) != {"coded_discharge_proxy"}:
        raise ValueError("This pilot trainer accepts only coded_discharge_proxy labels.")
    if set(frame["label_status"].dropna().astype(str)) != {"proxy_only_not_clinician_confirmed"}:
        raise ValueError("Unexpected label_status. Expected proxy_only_not_clinician_confirmed.")

    for col in NUMERIC_FEATURES:
        original = frame[col]
        numeric = pd.to_numeric(original, errors="coerce")
        if (original.notna() & numeric.isna()).any():
            raise ValueError(f"Non-numeric values in {col}.")
        if not np.isfinite(numeric.dropna().to_numpy(dtype=float)).all():
            raise ValueError(f"Infinite values in {col}.")
        frame[col] = numeric.astype(float)
    frame["chief_complaint_text"] = frame["chief_complaint_text"].fillna("").astype(str)
    if frame["chief_complaint_text"].str.strip().ne("").sum() == 0:
        raise ValueError("All chief complaints are blank; this pilot requires complaint text or a different validated feature set.")

    # Class-support report is based on independent patient groups, not encounter rows.
    support = frame.groupby("target_code_id").agg(
        encounters=("sample_id", "count"),
        distinct_patients=("patient_group_id", "nunique"),
        code_system=("target_code_system", "first"),
        code=("target_code", "first"),
        display=("target_display", "first"),
    ).reset_index()
    support["eligible_for_grouped_cv"] = support["distinct_patients"] >= args.min_patients_per_class
    support_rows = support.sort_values(["distinct_patients", "encounters"], ascending=False).to_dict("records")
    write_csv(REPORT_DIR / "class_support.csv", support_rows)

    eligible_labels = set(support.loc[support["eligible_for_grouped_cv"], "target_code_id"].astype(str))
    usable = frame[frame["target_code_id"].astype(str).isin(eligible_labels)].copy().reset_index(drop=True)
    classes = sorted(usable["target_code_id"].astype(str).unique())
    groups = usable["patient_group_id"].astype(str).to_numpy()
    y = usable["target_code_id"].astype(str).to_numpy()
    use_text = True
    use_numeric = [c for c in NUMERIC_FEATURES if usable[c].notna().any()]

    feasibility_base = {
        "created_at_utc": utc_now(),
        "dataset_path": str(path),
        "dataset_sha256": sha256_file(path),
        "rows_before_class_support_filter": int(len(frame)),
        "patient_groups_before_class_support_filter": int(frame["patient_group_id"].nunique()),
        "class_count_before_filter": int(frame["target_code_id"].nunique()),
        "min_distinct_patients_per_class": args.min_patients_per_class,
        "folds": args.folds,
        "eligible_class_count": len(classes),
        "rows_after_class_support_filter": int(len(usable)),
        "patient_groups_after_class_support_filter": int(usable["patient_group_id"].nunique()),
        "features": (["chief_complaint_text_tfidf"] if use_text else []) + use_numeric,
        "excluded_features": ["temperature", "126 inherited binary symptoms", "age", "sex", "medical history", "triage acuity", "disposition"],
        "label_policy": "First-listed source ICD code identity; coded discharge proxy only; not clinician-confirmed and not a canonical crosswalk.",
        "clinical_validation_complete": False,
        "approved_for_clinical_use": False,
        "production_model_modified": False,
    }
    if len(classes) < 2:
        feasibility_base.update({
            "training_started": False,
            "reason": "Fewer than two labels meet patient-group support requirement.",
        })
        write_json(REPORT_DIR / "training_feasibility.json", feasibility_base)
        raise ValueError(f"Only {len(classes)} labels meet support threshold. See {REPORT_DIR / 'class_support.csv'}.")
    if usable["patient_group_id"].nunique() < args.folds:
        feasibility_base.update({"training_started": False, "reason": "Insufficient distinct patient groups for requested folds."})
        write_json(REPORT_DIR / "training_feasibility.json", feasibility_base)
        raise ValueError("Insufficient distinct patient groups for requested folds.")

    splitter = StratifiedGroupKFold(n_splits=args.folds, shuffle=True, random_state=args.random_state)
    X = usable[["chief_complaint_text", *use_numeric]].copy()
    split_audit = []
    for fold, (tr, te) in enumerate(splitter.split(X, y, groups), start=1):
        missing_train = sorted(set(classes) - set(y[tr]))
        overlap = set(groups[tr]) & set(groups[te])
        if missing_train or overlap:
            raise ValueError(f"Fold {fold} not feasible: missing train classes={missing_train}, patient overlap={len(overlap)}.")
        split_audit.append({
            "fold": fold,
            "train_rows": int(len(tr)),
            "test_rows": int(len(te)),
            "train_patient_groups": int(len(set(groups[tr]))),
            "test_patient_groups": int(len(set(groups[te]))),
            "patient_group_overlap": 0,
            "test_class_count": int(len(set(y[te]))),
        })

    classifiers = {
        "dummy_majority": DummyClassifier(strategy="most_frequent"),
        "logistic_regression": LogisticRegression(max_iter=3000, class_weight="balanced", solver="lbfgs"),
        "random_forest": RandomForestClassifier(n_estimators=250, min_samples_leaf=2, class_weight="balanced_subsample", random_state=args.random_state, n_jobs=-1),
        "extra_trees": ExtraTreesClassifier(n_estimators=250, min_samples_leaf=2, class_weight="balanced", random_state=args.random_state, n_jobs=-1),
    }
    comparison = []
    metrics_by_model = {}
    all_oof = []
    for model_name, classifier in classifiers.items():
        print(f"Evaluating {model_name} ({args.folds}-fold patient-grouped CV)...")
        oof_pred = np.empty(len(y), dtype=object)
        oof_prob = np.zeros((len(y), len(classes)), dtype=float)
        seen = []
        for fold, (tr, te) in enumerate(splitter.split(X, y, groups), start=1):
            estimator = build_pipeline(clone(classifier), use_text, use_numeric)
            estimator.fit(X.iloc[tr], y[tr])
            pred = estimator.predict(X.iloc[te])
            proba = estimator.predict_proba(X.iloc[te])
            fitted_classes = list(estimator.named_steps["classifier"].classes_)
            for j, cls in enumerate(fitted_classes):
                oof_prob[te, classes.index(str(cls))] = proba[:, j]
            oof_pred[te] = pred
            seen.extend(te.tolist())
            for row_idx, true, predicted in zip(te, y[te], pred):
                all_oof.append({
                    "model_name": model_name,
                    "sample_id": str(usable.iloc[row_idx]["sample_id"]),
                    "patient_group_id": str(groups[row_idx]),
                    "actual_target_code_id": str(true),
                    "predicted_target_code_id": str(predicted),
                    "fold": fold,
                })
        if sorted(seen) != list(range(len(y))):
            raise RuntimeError(f"{model_name}: OOF prediction did not cover every eligible row exactly once.")
        m = metrics(y, oof_pred.astype(str), oof_prob, classes)
        metrics_by_model[model_name] = m
        comparison.append({"model_name": model_name, **m, "is_baseline": model_name == "dummy_majority"})

    candidates = [r for r in comparison if r["model_name"] != "dummy_majority"]
    candidates.sort(key=lambda r: (r["macro_f1"], r["balanced_accuracy"], r["top3_accuracy"], r["accuracy"]), reverse=True)
    selected = candidates[0]["model_name"]
    best_pipeline = build_pipeline(clone(classifiers[selected]), use_text, use_numeric)
    best_pipeline.fit(X, y)

    write_csv(REPORT_DIR / "model_comparison.csv", comparison)
    write_csv(REPORT_DIR / "cross_validation_predictions.csv", all_oof)
    best_metrics = metrics_by_model[selected]
    metrics_payload = {
        **feasibility_base,
        "training_started": True,
        "training_completed": True,
        "selected_model": selected,
        "selection_rule": "Highest out-of-fold macro-F1; tie-break by balanced accuracy, top-3 accuracy, then accuracy.",
        "model_metrics": metrics_by_model,
        "fold_audit": split_audit,
        "score_interpretation": "Top-3 is an uncalibrated ranking metric for source-code proxy labels, not diagnostic probability.",
        "limitations": [
            "This demo cohort is too small and sparse for clinical generalisation.",
            "Outcome labels are first-listed coded discharge proxies, not clinician-confirmed diagnoses.",
            "ICD-9-CM and ICD-10-CM code identities remain separate; no canonical disease crosswalk is claimed.",
            "Temperature and inherited symptoms are excluded; complaint text plus selected numeric triage values are used.",
            "This candidate is for a project demonstration and research feasibility only, not a clinical tool.",
        ],
    }
    write_json(REPORT_DIR / "cross_validation_metrics.json", metrics_payload)
    metadata = {
        "artifact_type": "limited_scope_research_pilot_only",
        "selected_model": selected,
        "created_at_utc": utc_now(),
        "dataset_sha256": feasibility_base["dataset_sha256"],
        "rows_used": int(len(usable)),
        "distinct_patient_groups_used": int(usable["patient_group_id"].nunique()),
        "classes_used": classes,
        "label_source": "coded_discharge_proxy",
        "target_type": "first_listed_source_icd_code_identity",
        "feature_columns": ["chief_complaint_text", *use_numeric],
        "cross_validation_folds": args.folds,
        "macro_f1": best_metrics["macro_f1"],
        "top3_accuracy": best_metrics["top3_accuracy"],
        "clinical_validation_complete": False,
        "approved_for_clinical_use": False,
        "production_model_modified": False,
    }
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    if ARTIFACT.exists() and args.force:
        backup = ARTIFACT.with_name(ARTIFACT.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(ARTIFACT, backup)
    elif ARTIFACT.exists() and not args.force:
        raise FileExistsError(f"Candidate already exists; use --force to back up and replace: {ARTIFACT}")
    joblib.dump({"pipeline": best_pipeline, "metadata": metadata}, ARTIFACT)
    write_json(MODEL_DIR / "candidate_model_metadata.json", metadata)

    feasibility_base.update({
        "training_started": True,
        "training_completed": True,
        "selected_model": selected,
        "artifact_path": str(ARTIFACT.relative_to(BACKEND_ROOT)),
        "report_directory": str(REPORT_DIR.relative_to(BACKEND_ROOT)),
        "production_model_modified": False,
    })
    write_json(REPORT_DIR / "training_feasibility.json", feasibility_base)
    print("\nLIMITED-SCOPE PHASE 3 PILOT TRAINING COMPLETED")
    print(f"Selected model: {selected}")
    print(f"Rows used: {len(usable)}; patient groups: {usable['patient_group_id'].nunique()}; source-code classes: {len(classes)}")
    print(f"Grouped CV macro-F1: {best_metrics['macro_f1']:.4f}")
    print(f"Grouped CV top-3 accuracy: {best_metrics['top3_accuracy']:.4f}")
    print(f"Artifact: {ARTIFACT}")
    print(f"Reports: {REPORT_DIR}")
    print("Clinical validation: NOT complete. Production model: unchanged.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Train limited-scope multimodal V2 complaint+vitals pilot.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--folds", type=int, default=3)
    parser.add_argument("--min-patients-per-class", type=int, default=None)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.folds < 2:
        parser.error("--folds must be at least 2")
    if args.min_patients_per_class is None:
        args.min_patients_per_class = args.folds
    if args.min_patients_per_class < args.folds:
        parser.error("--min-patients-per-class cannot be lower than --folds")
    try:
        return train(args)
    except Exception as exc:
        print(f"PHASE 3 PILOT TRAINING BLOCKED/FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
