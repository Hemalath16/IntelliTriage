#!/usr/bin/env python3
"""Train and evaluate the IntelliTriage Multimodal V2 research candidate.

Reads only the reviewed Phase 2 final dataset. Compares several classical ML
candidates using patient-grouped, stratified cross-validation, writes out-of-fold
metrics/predictions, then fits the selected estimator on all eligible rows.

This script is research-only. It does not modify the active model, production API,
triage urgency rules, or clinical routing. It does not treat its scores as calibrated
clinical probabilities or a diagnosis.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
from collections import Counter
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
    from sklearn.impute import MissingIndicator, SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import (
        accuracy_score,
        balanced_accuracy_score,
        classification_report,
        confusion_matrix,
        f1_score,
        precision_score,
        recall_score,
    )
    from sklearn.model_selection import StratifiedGroupKFold
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
except ImportError as exc:  # pragma: no cover - environment-specific
    raise SystemExit(
        "Phase 3 dependencies are missing. From src/backend run: "
        "python -m pip install -r ml/requirements-phase3.txt"
    ) from exc

SCRIPT_PATH = Path(__file__).resolve()
ML_ROOT = SCRIPT_PATH.parent
BACKEND_ROOT = ML_ROOT.parent
DATA_ROOT = ML_ROOT / "data" / "multimodal_v2"
DEFAULT_DATASET = DATA_ROOT / "multimodal_v2_training.csv"
LEGACY_SCHEMA = ML_ROOT / "disease_feature_schema.json"
V2_SCHEMA = ML_ROOT / "schemas" / "multimodal_v2_feature_schema.json"
MODEL_DIR = ML_ROOT / "models" / "multimodal_v2"
REPORT_DIR = ML_ROOT / "reports" / "multimodal_v2"
ARTIFACT_PATH = MODEL_DIR / "intellitriage_multimodal_v2_candidate.joblib"

VITAL_COLUMNS = [
    "temperature_c",
    "heart_rate_bpm",
    "respiratory_rate_per_min",
    "oxygen_saturation_percent",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "pain_score_0_10",
]
REQUIRED_METADATA = [
    "sample_id",
    "patient_group_id",
    "dataset_source",
    "dataset_version",
    "source_encounter_id",
    "index_time",
]
REQUIRED_LABELS = [
    "source_diagnosis_code",
    "source_diagnosis_code_system",
    "canonical_disease_id",
    "canonical_disease_name",
    "label_source",
    "label_status",
    "is_primary_diagnosis",
]
ALLOWED_LABEL_SOURCES = {
    "clinician_confirmed",
    "adjudicated_research",
    "coded_discharge_proxy",
    "source_dataset_label",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_symptom_columns() -> list[str]:
    """Return only symptom columns explicitly approved in the Phase 2 V2 review."""
    if not LEGACY_SCHEMA.exists():
        raise FileNotFoundError(f"Legacy feature schema is missing: {LEGACY_SCHEMA}")
    if not V2_SCHEMA.exists():
        raise FileNotFoundError(f"Reviewed V2 feature schema is missing: {V2_SCHEMA}")

    legacy = json.loads(LEGACY_SCHEMA.read_text(encoding="utf-8"))
    legacy_features = [
        item.get("dataset_column")
        for item in legacy.get("input_features", [])
        if isinstance(item, dict)
        and item.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    if len(legacy_features) != 126 or any(not x for x in legacy_features) or len(set(legacy_features)) != 126:
        raise ValueError("The inherited baseline schema must define exactly 126 unique symptom columns.")

    v2 = json.loads(V2_SCHEMA.read_text(encoding="utf-8"))
    symptom_spec = v2.get("features", {}).get("symptoms", {})
    if symptom_spec.get("feature_review_status") != "reviewed_with_explicit_inclusions_and_exclusions":
        raise ValueError("Phase 2 symptom review is not finalized. Run complete_multimodal_v2_phase2.py --finalize before training.")
    definitions = symptom_spec.get("columns", [])
    if len(definitions) != 126:
        raise ValueError(f"V2 schema must retain all 126 symptom definitions; found {len(definitions)}.")
    schema_names = {item.get("feature_name") for item in definitions if isinstance(item, dict)}
    if schema_names != set(legacy_features):
        raise ValueError("V2 symptom definitions do not match the 126 inherited symptom columns.")

    features = [
        item.get("feature_name")
        for item in definitions
        if isinstance(item, dict)
        and item.get("default_model_input") is True
        and item.get("source_mapping_status") == "clinically_reviewed_approved"
    ]
    if not features or len(features) != len(set(features)):
        raise ValueError("No unique Phase 2-approved symptom features are enabled for V2 training.")
    declared_active = symptom_spec.get("active_feature_count")
    if declared_active is not None and declared_active != len(features):
        raise ValueError("V2 active_feature_count does not match the explicitly approved symptom features.")
    return features


def load_and_validate_dataset(path: Path, requested_label_source: str) -> tuple[pd.DataFrame, list[str], dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Phase 2 final dataset not found: {path}\n"
            "Complete Phase 2 review sheets and run complete_multimodal_v2_phase2.py --finalize first."
        )

    symptoms = read_symptom_columns()
    required = REQUIRED_METADATA + REQUIRED_LABELS + ["canonical_disease_name"] + VITAL_COLUMNS + symptoms
    frame = pd.read_csv(path, dtype={
        "sample_id": "string",
        "patient_group_id": "string",
        "source_encounter_id": "string",
        "source_diagnosis_code": "string",
        "source_diagnosis_code_system": "string",
        "canonical_disease_id": "string",
    }, keep_default_na=True)
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError("Final Phase 2 dataset is missing required columns: " + ", ".join(missing))
    if frame.empty:
        raise ValueError("Final Phase 2 dataset contains no records.")

    errors: list[str] = []
    for col in REQUIRED_METADATA + ["canonical_disease_id", "canonical_disease_name", "label_source", "label_status"]:
        if frame[col].isna().any() or frame[col].astype(str).str.strip().eq("").any():
            errors.append(f"Required field {col!r} contains empty values.")
    if frame["sample_id"].duplicated().any():
        errors.append("sample_id values are not unique.")
    if frame["source_encounter_id"].duplicated().any():
        errors.append("source_encounter_id values are not unique; expected one row per encounter.")
    if frame["patient_group_id"].nunique(dropna=True) < 2:
        errors.append("At least two distinct patient_group_id values are required.")

    valid_sources = set(frame["label_source"].dropna().astype(str))
    invalid_sources = sorted(valid_sources - ALLOWED_LABEL_SOURCES)
    if invalid_sources:
        errors.append(f"Unsupported label_source values: {invalid_sources}")

    if frame["label_status"].astype(str).ne("approved_for_research").any():
        counts = frame["label_status"].value_counts(dropna=False).to_dict()
        errors.append(
            "Final dataset contains rows not marked approved_for_research: "
            + json.dumps({str(k): int(v) for k, v in counts.items()})
        )
    if frame["is_primary_diagnosis"].astype(str).str.casefold().ne("true").any():
        errors.append("Final dataset contains rows that are not explicitly marked is_primary_diagnosis=true.")

    label_sources = set(frame["label_source"].dropna().astype(str))
    if label_sources != {requested_label_source}:
        errors.append(
            f"This run is configured for label_source={requested_label_source!r}, "
            f"but the file contains {sorted(label_sources)}. Do not mix label provenance in one run."
        )

    # Preserve unknown symptoms as missing values. Any nonblank symptom must be 0 or 1.
    for col in symptoms:
        original = frame[col]
        nonblank = original.notna()
        converted = pd.to_numeric(original, errors="coerce")
        bad = nonblank & (converted.isna() | ~converted.isin([0, 1]))
        if bad.any():
            errors.append(f"Symptom feature {col!r} has values other than 0, 1, or blank.")
        frame[col] = converted.astype(float)

    for col in VITAL_COLUMNS:
        original = frame[col]
        converted = pd.to_numeric(original, errors="coerce")
        bad = original.notna() & converted.isna()
        if bad.any():
            errors.append(f"Vital feature {col!r} contains nonnumeric values.")
        if col == "pain_score_0_10":
            outside_scale = converted.notna() & ~converted.between(0.0, 10.0)
            if outside_scale.any():
                errors.append("pain_score_0_10 must be within the documented 0-10 scale.")
        finite = converted.dropna().map(math.isfinite)
        if not finite.all():
            errors.append(f"Vital feature {col!r} contains infinite values.")
        frame[col] = converted.astype(float)

    if errors:
        raise ValueError("Phase 2 dataset validation failed:\n - " + "\n - ".join(errors))

    # Phase 3 v1 uses reviewed symptoms and vital signs only. Age/sex require a separate
    # fairness review; history codes require an approved history-code mapping; complaint
    # text remains disabled until a text/PHI review. Label columns are never predictors.
    feature_columns = symptoms + VITAL_COLUMNS
    report = {
        "dataset_path": str(path),
        "dataset_sha256": sha256_file(path),
        "row_count_before_support_filter": int(len(frame)),
        "patient_group_count_before_support_filter": int(frame["patient_group_id"].nunique()),
        "label_source": requested_label_source,
        "feature_count": len(feature_columns),
        "symptom_feature_count": len(symptoms),
        "vital_feature_count": len(VITAL_COLUMNS),
        "excluded_feature_groups": {
            "chief_complaint_text": "used only for reviewed symptom extraction during preprocessing; not retained as a model input",
            "age_years_and_recorded_sex": "excluded from current V2 training scope",
            "medical_history": "excluded from current V2 training scope",
        },
    }
    return frame, feature_columns, report


def make_preprocessor(symptoms: list[str]) -> ColumnTransformer:
    # Phase 2 maps explicit symptom presence to 1 and leaves every unmentioned symptom blank.
    # Fill the numeric input channel with 0 but retain a separate missingness indicator for
    # every symptom: value=0 + missing=1 means unknown/unmentioned, not confirmed absence.
    # Vitals use fold-local median imputation plus their own missingness indicators.
    vitals = list(VITAL_COLUMNS)
    return ColumnTransformer(
        transformers=[
            ("symptom_values", SimpleImputer(strategy="constant", fill_value=0, keep_empty_features=True), symptoms),
            ("vital_values", Pipeline([
                ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                ("scale", StandardScaler()),
            ]), vitals),
            ("symptom_missing", MissingIndicator(features="all"), symptoms),
            ("vital_missing", MissingIndicator(features="all"), vitals),
        ],
        remainder="drop",
        sparse_threshold=0.0,
        verbose_feature_names_out=True,
    )


def create_estimators(symptoms: list[str]) -> dict[str, Pipeline]:
    def build(classifier: Any) -> Pipeline:
        return Pipeline([
            ("preprocess", make_preprocessor(symptoms)),
            ("classifier", classifier),
        ])

    return {
        "dummy_majority": build(DummyClassifier(strategy="most_frequent")),
        "logistic_regression": build(LogisticRegression(
            max_iter=3000,
            class_weight="balanced",
            C=1.0,
            solver="lbfgs",
            random_state=42,
        )),
        "random_forest": build(RandomForestClassifier(
            n_estimators=400,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        )),
        "extra_trees": build(ExtraTreesClassifier(
            n_estimators=400,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )),
    }


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is None:
        columns = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def prepare_output_dirs(force: bool) -> None:
    if ARTIFACT_PATH.exists() and not force:
        raise FileExistsError(
            f"Candidate artifact already exists: {ARTIFACT_PATH}. "
            "Use --force to create a timestamped backup before replacing it."
        )
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    if force:
        for path in [ARTIFACT_PATH]:
            if path.exists():
                backup = path.with_name(path.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
                shutil.copy2(path, backup)
                print(f"BACKUP: {backup}")


def class_support_report(frame: pd.DataFrame, label_col: str, min_patients: int) -> tuple[list[str], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    counts = frame.groupby(label_col).agg(
        encounter_count=("sample_id", "count"),
        patient_count=("patient_group_id", "nunique"),
    )
    supported: list[str] = []
    for disease_id, row in counts.sort_index().iterrows():
        patients = int(row["patient_count"])
        encounters = int(row["encounter_count"])
        is_supported = patients >= min_patients and encounters >= min_patients
        if is_supported:
            supported.append(str(disease_id))
        rows.append({
            "canonical_disease_id": str(disease_id),
            "encounter_count": encounters,
            "distinct_patient_count": patients,
            "included_in_cv": is_supported,
            "reason": "supported" if is_supported else f"requires at least {min_patients} distinct patients and encounters",
        })
    return supported, rows


def top_k_hit(y_true: str, probability_row: np.ndarray, model_classes: np.ndarray, k: int = 3) -> bool:
    order = np.argsort(probability_row)[::-1][: min(k, len(model_classes))]
    ranked = {str(model_classes[i]) for i in order}
    return str(y_true) in ranked


def evaluate_candidate(
    name: str,
    estimator: Pipeline,
    X: pd.DataFrame,
    y: np.ndarray,
    groups: np.ndarray,
    splitter: StratifiedGroupKFold,
    all_labels: list[str],
    sample_ids: np.ndarray,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    y_oof: list[str] = []
    y_pred: list[str] = []
    oof_rows: list[dict[str, Any]] = []
    top3_hits: list[bool] = []
    fold_audit: list[dict[str, Any]] = []

    splits = list(splitter.split(X, y, groups))
    seen_test_indices: list[int] = []
    for fold_number, (train_idx, test_idx) in enumerate(splits, start=1):
        train_groups = set(groups[train_idx])
        test_groups = set(groups[test_idx])
        overlap = train_groups.intersection(test_groups)
        if overlap:
            raise RuntimeError(f"Patient-group leakage found in fold {fold_number}: {len(overlap)} groups overlap.")

        fold_model = clone(estimator)
        fold_model.fit(X.iloc[train_idx], y[train_idx])
        predicted = fold_model.predict(X.iloc[test_idx]).astype(str)
        classifier = fold_model.named_steps["classifier"]
        probabilities = fold_model.predict_proba(X.iloc[test_idx])
        classes = np.asarray(classifier.classes_).astype(str)
        missing_train_classes = sorted(set(all_labels) - set(classes))
        if missing_train_classes:
            raise ValueError(
                f"Fold {fold_number} training partition is missing classes {missing_train_classes}. "
                "The group-aware split cannot evaluate all selected classes. Increase data or reduce --folds only with justification."
            )

        for local_pos, original_idx in enumerate(test_idx):
            true_label = str(y[original_idx])
            pred_label = str(predicted[local_pos])
            hit = top_k_hit(true_label, probabilities[local_pos], classes, k=3)
            top3_hits.append(hit)
            y_oof.append(true_label)
            y_pred.append(pred_label)
            ranked_indices = np.argsort(probabilities[local_pos])[::-1][: min(3, len(classes))]
            ranked = [(str(classes[j]), float(probabilities[local_pos][j])) for j in ranked_indices]
            row: dict[str, Any] = {
                "model_name": name,
                "fold": fold_number,
                "sample_id": str(sample_ids[original_idx]),
                "patient_group_id": str(groups[original_idx]),
                "actual_canonical_disease_id": true_label,
                "predicted_canonical_disease_id": pred_label,
                "top3_hit": hit,
            }
            for rank in range(3):
                if rank < len(ranked):
                    row[f"top{rank + 1}_disease_id"] = ranked[rank][0]
                    row[f"top{rank + 1}_uncalibrated_score"] = ranked[rank][1]
                else:
                    row[f"top{rank + 1}_disease_id"] = ""
                    row[f"top{rank + 1}_uncalibrated_score"] = ""
            oof_rows.append(row)
        seen_test_indices.extend(test_idx.tolist())
        fold_audit.append({
            "fold": fold_number,
            "train_rows": int(len(train_idx)),
            "test_rows": int(len(test_idx)),
            "train_patient_groups": int(len(train_groups)),
            "test_patient_groups": int(len(test_groups)),
            "overlapping_patient_groups": 0,
        })

    if sorted(seen_test_indices) != list(range(len(X))):
        raise RuntimeError("Cross-validation did not predict each eligible row exactly once.")

    metrics = {
        "model_name": name,
        "rows_evaluated_out_of_fold": int(len(y_oof)),
        "accuracy": float(accuracy_score(y_oof, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_oof, y_pred)),
        "macro_precision": float(precision_score(y_oof, y_pred, labels=all_labels, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_oof, y_pred, labels=all_labels, average="macro", zero_division=0)),
        "macro_f1": float(f1_score(y_oof, y_pred, labels=all_labels, average="macro", zero_division=0)),
        "top3_accuracy": float(np.mean(top3_hits)),
        "folds": fold_audit,
    }
    metrics["classification_report"] = classification_report(
        y_oof, y_pred, labels=all_labels, output_dict=True, zero_division=0
    )
    metrics["confusion_matrix"] = confusion_matrix(y_oof, y_pred, labels=all_labels).tolist()
    return metrics, oof_rows


def train(args: argparse.Namespace) -> int:
    dataset_path = args.dataset.resolve()
    frame, all_features, dataset_meta = load_and_validate_dataset(dataset_path, args.label_source)
    support_labels, support_rows = class_support_report(frame, "canonical_disease_id", args.min_patients_per_class)
    write_csv(REPORT_DIR / "class_support.csv", support_rows)

    excluded = set(frame["canonical_disease_id"].astype(str)) - set(support_labels)
    usable = frame[frame["canonical_disease_id"].astype(str).isin(support_labels)].copy()
    support_summary = {
        "selected_class_count": len(support_labels),
        "excluded_class_count": len(excluded),
        "min_distinct_patients_per_class": args.min_patients_per_class,
        "excluded_classes": sorted(excluded),
    }
    if len(support_labels) < 2:
        write_json(REPORT_DIR / "training_feasibility.json", {
            "created_at_utc": utc_now(),
            **dataset_meta,
            **support_summary,
            "training_started": False,
            "reason": "Fewer than two disease classes meet the minimum patient-support requirement. No candidate model was fitted.",
            "next_action": "Obtain additional appropriately approved patient-level data or use a prospectively justified lower fold count. Do not reduce the threshold merely to obtain a model artifact.",
        })
        raise ValueError(
            "Training blocked: fewer than two disease classes have enough distinct patients "
            f"for {args.folds}-fold group validation. See ml/reports/multimodal_v2/training_feasibility.json and class_support.csv."
        )

    usable = usable.reset_index(drop=True)
    X = usable[all_features].copy()
    y = usable["canonical_disease_id"].astype(str).to_numpy()
    groups = usable["patient_group_id"].astype(str).to_numpy()
    sample_ids = usable["sample_id"].astype(str).to_numpy()
    classes = sorted(set(y))

    if len(set(groups)) < args.folds:
        raise ValueError(
            f"Only {len(set(groups))} distinct patient groups remain; {args.folds}-fold grouped validation requires at least {args.folds}."
        )

    splitter = StratifiedGroupKFold(n_splits=args.folds, shuffle=True, random_state=args.random_state)
    # Preflight the folds before fitting any estimator. All selected classes must be represented
    # in every training partition; groups must never overlap.
    split_audit = []
    for fold_number, (train_idx, test_idx) in enumerate(splitter.split(X, y, groups), start=1):
        train_classes = set(y[train_idx])
        test_classes = set(y[test_idx])
        missing = sorted(set(classes) - train_classes)
        if missing:
            raise ValueError(f"Fold {fold_number} has labels absent from training: {missing}. More patient groups per label are needed.")
        overlap = set(groups[train_idx]).intersection(set(groups[test_idx]))
        if overlap:
            raise RuntimeError(f"Patient-group leakage detected before training in fold {fold_number}.")
        split_audit.append({
            "fold": fold_number,
            "train_rows": int(len(train_idx)),
            "test_rows": int(len(test_idx)),
            "train_patient_groups": int(len(set(groups[train_idx]))),
            "test_patient_groups": int(len(set(groups[test_idx]))),
            "test_classes_present": int(len(test_classes)),
            "selected_class_count": int(len(classes)),
            "patient_group_overlap": 0,
        })

    prepare_output_dirs(args.force)
    symptom_count = len([c for c in all_features if c not in VITAL_COLUMNS])
    models = create_estimators([c for c in all_features if c not in VITAL_COLUMNS])
    comparison_rows: list[dict[str, Any]] = []
    prediction_rows: list[dict[str, Any]] = []
    full_metrics: dict[str, Any] = {}

    for name, estimator in models.items():
        print(f"Evaluating {name} with {args.folds}-fold patient-grouped CV...")
        metrics, oof_rows = evaluate_candidate(name, estimator, X, y, groups, splitter, classes, sample_ids)
        full_metrics[name] = metrics
        comparison_rows.append({
            "model_name": name,
            "accuracy": metrics["accuracy"],
            "balanced_accuracy": metrics["balanced_accuracy"],
            "macro_precision": metrics["macro_precision"],
            "macro_recall": metrics["macro_recall"],
            "macro_f1": metrics["macro_f1"],
            "top3_accuracy": metrics["top3_accuracy"],
            "is_trainable_candidate": name != "dummy_majority",
        })
        prediction_rows.extend(oof_rows)

    eligible_candidates = [r for r in comparison_rows if r["is_trainable_candidate"]]
    eligible_candidates.sort(
        key=lambda r: (r["macro_f1"], r["balanced_accuracy"], r["top3_accuracy"], r["accuracy"]),
        reverse=True,
    )
    selected_name = eligible_candidates[0]["model_name"]
    selected_estimator = clone(models[selected_name])
    selected_estimator.fit(X, y)

    write_csv(REPORT_DIR / "model_comparison.csv", comparison_rows)
    write_csv(REPORT_DIR / "cross_validation_predictions.csv", prediction_rows)

    selected_metrics = full_metrics[selected_name]
    per_class = selected_metrics["classification_report"]
    per_class_rows = []
    for label in classes:
        values = per_class.get(label, {})
        per_class_rows.append({
            "canonical_disease_id": label,
            "precision": values.get("precision", 0.0),
            "recall": values.get("recall", 0.0),
            "f1_score": values.get("f1-score", 0.0),
            "support": values.get("support", 0),
        })
    write_csv(REPORT_DIR / "selected_model_per_class_metrics.csv", per_class_rows)

    cm = selected_metrics["confusion_matrix"]
    cm_path = REPORT_DIR / "selected_model_confusion_matrix.csv"
    with cm_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["actual_vs_predicted", *classes])
        for label, row in zip(classes, cm):
            writer.writerow([label, *row])

    metrics_payload = {
        "created_at_utc": utc_now(),
        "evaluation_method": f"{args.folds}-fold StratifiedGroupKFold; patient_group_id groups are disjoint across train/test folds",
        "dataset": dataset_meta,
        "class_support": support_summary,
        "selected_model": selected_name,
        "selection_rule": "Highest out-of-fold macro-F1; ties broken by balanced accuracy, top-3 accuracy, then accuracy. Dummy majority model is a baseline only.",
        "candidate_metrics": full_metrics,
        "selected_model_metrics": selected_metrics,
        "score_interpretation": "Top-3 scores are uncalibrated model ranking scores, not calibrated clinical probabilities and not diagnostic certainty.",
        "known_limitations": [
            "If labels originate from MIMIC-IV-ED discharge coding, they remain coded_discharge_proxy labels, not clinician-confirmed ground truth.",
            "The MIMIC-IV-ED Demo is a small subset and does not support broad clinical generalisation.",
            "Cross-validation on this dataset is internal research evaluation, not independent external or local validation.",
            "Candidate selection on cross-validation results can be optimistic; an independent external test cohort is still required.",
            "Age, sex and medical history are excluded from the current V2 training scope. Raw chief-complaint text is used only to derive reviewed symptom indicators and is not a model input.",
            "No probability calibration was attempted; score outputs must not be displayed as calibrated probabilities.",
            "No clinical urgency category is predicted by this disease-candidate model.",
        ],
        "clinical_validation_complete": False,
        "approved_for_clinical_use": False,
        "production_model_modified": False,
    }
    write_json(REPORT_DIR / "cross_validation_metrics.json", metrics_payload)

    artifact_metadata = {
        "artifact_type": "research_candidate_only",
        "model_name": selected_name,
        "model_version": "intellitriage-multimodal-research-v2-candidate-1",
        "created_at_utc": utc_now(),
        "dataset_sha256": dataset_meta["dataset_sha256"],
        "dataset_path_at_training": str(dataset_path),
        "dataset_rows_used": int(len(usable)),
        "distinct_patient_groups_used": int(len(set(groups))),
        "label_source": args.label_source,
        "label_status_required": "approved_for_research",
        "target_column": "canonical_disease_id",
        "feature_columns": all_features,
        "symptom_feature_count": symptom_count,
        "vital_feature_columns": VITAL_COLUMNS,
        "excluded_feature_groups": dataset_meta["excluded_feature_groups"],
        "classes": classes,
        "cross_validation_folds": args.folds,
        "cross_validation_macro_f1": selected_metrics["macro_f1"],
        "cross_validation_top3_accuracy": selected_metrics["top3_accuracy"],
        "score_type": "uncalibrated_model_ranking_score_not_clinical_probability",
        "clinical_validation_complete": False,
        "approved_for_clinical_use": False,
        "production_model_modified": False,
    }
    joblib.dump({"pipeline": selected_estimator, "metadata": artifact_metadata}, ARTIFACT_PATH)
    write_json(MODEL_DIR / "candidate_model_metadata.json", artifact_metadata)

    feasibility = {
        "created_at_utc": utc_now(),
        "training_started": True,
        "training_completed": True,
        "dataset": dataset_meta,
        "class_support": support_summary,
        "fold_audit": split_audit,
        "selected_model": selected_name,
        "artifact_path": str(ARTIFACT_PATH.relative_to(BACKEND_ROOT)),
        "report_directory": str(REPORT_DIR.relative_to(BACKEND_ROOT)),
        "production_model_modified": False,
    }
    write_json(REPORT_DIR / "training_feasibility.json", feasibility)

    print("\nPHASE 3 CANDIDATE TRAINING COMPLETED")
    print(f"Selected model: {selected_name}")
    print(f"Eligible rows: {len(usable)}; patient groups: {len(set(groups))}; classes: {len(classes)}")
    print(f"Grouped CV macro-F1: {selected_metrics['macro_f1']:.4f}")
    print(f"Grouped CV top-3 accuracy: {selected_metrics['top3_accuracy']:.4f}")
    print(f"Candidate artifact: {ARTIFACT_PATH}")
    print(f"Reports: {REPORT_DIR}")
    print("Production model: unchanged.")
    print("Clinical validation / deployment approval: NOT completed.")
    return 0


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Train and compare the separate IntelliTriage Multimodal V2 research candidate.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="Phase 2 final V2 CSV.")
    parser.add_argument("--label-source", choices=sorted(ALLOWED_LABEL_SOURCES), default="coded_discharge_proxy", help="Run one label-provenance cohort at a time; no mixing.")
    parser.add_argument("--folds", type=int, default=5, help="Patient-grouped stratified folds (default: 5).")
    parser.add_argument("--min-patients-per-class", type=int, default=None, help="Minimum distinct patients per class; defaults to number of folds.")
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--force", action="store_true", help="Back up an existing candidate artifact before replacing it.")
    args = parser.parse_args()

    if args.folds < 2:
        parser.error("--folds must be at least 2.")
    if args.min_patients_per_class is None:
        args.min_patients_per_class = args.folds
    if args.min_patients_per_class < args.folds:
        parser.error("--min-patients-per-class cannot be lower than --folds.")
    try:
        return train(args)
    except Exception as exc:
        print(f"PHASE 3 TRAINING BLOCKED/FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
