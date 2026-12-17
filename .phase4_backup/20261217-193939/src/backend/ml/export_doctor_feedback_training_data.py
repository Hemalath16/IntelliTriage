"""Export supported, doctor-confirmed feedback as de-identified training rows.

No patient names, patient IDs, visit IDs, assignment IDs or doctor IDs are
written to the exported CSV. The output is a candidate-training dataset only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = BACKEND_ROOT / "ml" / "disease_feature_schema.json"
DEFAULT_MODEL = BACKEND_ROOT / "ml" / "models" / "intellitriage_sparse_symptom_model.joblib"
DEFAULT_TRAINER = BACKEND_ROOT / "ml" / "train_sparse_symptom_model.py"
TARGET_COLUMN = "Prognosis"
EXPECTED_MODEL_VERSION = "intellitriage-symbipredict-sparse-symptoms-v1"


def norm(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").casefold())


def find_dataset(explicit: str | None) -> Path:
    if explicit:
        candidate = Path(explicit).expanduser().resolve()
        if not candidate.is_file():
            raise FileNotFoundError(f"Dataset CSV not found: {candidate}")
        return candidate

    excluded = {".git", ".venv", "venv", "node_modules", "backend_local_backup"}
    matches = []
    for path in BACKEND_ROOT.rglob("symbipredict_2022.csv"):
        if not any(part in excluded for part in path.parts):
            matches.append(path)
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise FileNotFoundError(
            "Could not locate symbipredict_2022.csv. Run this script again with --dataset <full CSV path>."
        )
    raise RuntimeError(
        "More than one symbipredict_2022.csv was found. Specify the intended file with --dataset."
    )


def fetch_all_feedback(client) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    page_size = 500
    while True:
        result = (
            client.table("disease_prediction_feedback")
            .select(
                "id, prediction_result_id, patient_id, visit_id, assignment_id, "
                "doctor_user_id, model_version, feedback_status, confirmed_diagnosis, created_at"
            )
            .order("created_at")
            .range(offset, offset + page_size - 1)
            .execute()
        )
        page = result.data or []
        rows.extend(page)
        if len(page) < page_size:
            break
        offset += page_size
    return rows


def fetch_symptoms_by_visit(client, visit_ids: list[str]) -> dict[str, list[str]]:
    output: dict[str, list[str]] = {}
    batch_size = 100
    for start in range(0, len(visit_ids), batch_size):
        batch = visit_ids[start:start + batch_size]
        result = (
            client.table("patient_symptoms")
            .select("visit_id, symptom_name")
            .in_("visit_id", batch)
            .execute()
        )
        for row in result.data or []:
            visit_id = str(row.get("visit_id") or "")
            symptom = row.get("symptom_name")
            if visit_id and isinstance(symptom, str) and symptom.strip():
                output.setdefault(visit_id, []).append(symptom)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export doctor-confirmed prediction feedback and train a separate candidate model."
    )
    parser.add_argument("--dataset", help="Path to the original symbipredict_2022.csv; auto-detected if omitted.")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA))
    parser.add_argument("--model-artifact", default=str(DEFAULT_MODEL))
    parser.add_argument("--output-dir", default=str(BACKEND_ROOT / "ml" / "models" / "feedback_candidates"))
    parser.add_argument("--export-only", action="store_true", help="Export rows without starting candidate training.")
    args = parser.parse_args()

    load_dotenv(BACKEND_ROOT / ".env")
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not service_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in src/backend/.env")

    dataset_path = find_dataset(args.dataset)
    schema_path = Path(args.schema).expanduser().resolve()
    model_path = Path(args.model_artifact).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    if not schema_path.is_file():
        raise FileNotFoundError(f"Feature schema not found: {schema_path}")
    if not model_path.is_file():
        raise FileNotFoundError(f"Current sparse model artifact not found: {model_path}")

    base = pd.read_csv(dataset_path)
    if TARGET_COLUMN not in base.columns:
        raise ValueError(f"Original dataset must contain {TARGET_COLUMN!r}")

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    input_features = schema.get("input_features")
    if not isinstance(input_features, list):
        raise ValueError("Feature schema input_features is missing")

    symptom_features = [
        entry for entry in input_features
        if entry.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    dataset_columns = [entry["dataset_column"] for entry in symptom_features]
    missing_columns = [column for column in dataset_columns if column not in base.columns]
    if missing_columns:
        raise ValueError(f"Original dataset is missing schema features: {missing_columns[:10]}")

    artifact = joblib.load(model_path)
    model_version = str(artifact.get("model_version") or "")
    if model_version != EXPECTED_MODEL_VERSION:
        raise ValueError(
            f"Current model version {model_version!r} does not match the reviewed feedback trainer's expected version {EXPECTED_MODEL_VERSION!r}."
        )
    class_labels = artifact.get("class_labels")
    if not class_labels and hasattr(artifact.get("model"), "classes_"):
        class_labels = artifact["model"].classes_.tolist()
    if not class_labels:
        raise ValueError("Current model artifact does not contain disease class labels")

    label_lookup = {norm(label): str(label) for label in class_labels}
    feature_lookup: dict[str, str] = {}
    for entry in symptom_features:
        column = entry["dataset_column"]
        for alias in (entry.get("normalized_input_key"), column):
            if alias:
                feature_lookup[norm(alias)] = column

    client = create_client(supabase_url, service_key)
    feedback_rows = fetch_all_feedback(client)
    visit_ids = sorted({
        str(row.get("visit_id")) for row in feedback_rows if row.get("visit_id")
    })
    symptoms_by_visit = fetch_symptoms_by_visit(client, visit_ids) if visit_ids else {}

    accepted_rows: list[dict[str, Any]] = []
    skipped = {
        "missing_confirmed_diagnosis": 0,
        "unsupported_diagnosis_label": 0,
        "model_version_mismatch": 0,
        "no_saved_symptoms": 0,
        "no_symptoms_in_model_schema": 0,
        "duplicate_feedback_for_same_visit_label": 0,
        "unsupported_feedback_status": 0,
    }
    seen: set[tuple[str, str, tuple[str, ...]]] = set()

    for feedback in feedback_rows:
        status = str(feedback.get("feedback_status") or "").upper()
        if status not in {"CORRECT", "PARTIALLY_CORRECT", "INCORRECT"}:
            skipped["unsupported_feedback_status"] += 1
            continue
        diagnosis = str(feedback.get("confirmed_diagnosis") or "").strip()
        if not diagnosis:
            skipped["missing_confirmed_diagnosis"] += 1
            continue
        if str(feedback.get("model_version") or "") != model_version:
            skipped["model_version_mismatch"] += 1
            continue
        label = label_lookup.get(norm(diagnosis))
        if not label:
            skipped["unsupported_diagnosis_label"] += 1
            continue

        visit_id = str(feedback.get("visit_id") or "")
        symptoms = symptoms_by_visit.get(visit_id, [])
        if not symptoms:
            skipped["no_saved_symptoms"] += 1
            continue

        matched_columns = sorted({
            feature_lookup[norm(symptom)]
            for symptom in symptoms
            if norm(symptom) in feature_lookup
        })
        if not matched_columns:
            skipped["no_symptoms_in_model_schema"] += 1
            continue

        vector_signature = tuple(matched_columns)
        dedupe_key = (visit_id, label, vector_signature)
        if dedupe_key in seen:
            skipped["duplicate_feedback_for_same_visit_label"] += 1
            continue
        seen.add(dedupe_key)

        record = {column: 0 for column in base.columns if column != TARGET_COLUMN}
        for column in matched_columns:
            record[column] = 1
        record[TARGET_COLUMN] = label
        accepted_rows.append(record)

    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    export_path = output_dir / f"doctor_feedback_training_rows_{stamp}.csv"
    report_path = output_dir / f"doctor_feedback_training_report_{stamp}.json"

    feedback_frame = pd.DataFrame(accepted_rows, columns=base.columns)
    feedback_frame.to_csv(export_path, index=False)

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_version": model_version,
        "feature_schema_version": artifact.get("feature_schema_version"),
        "base_dataset": str(dataset_path),
        "feedback_records_read": len(feedback_rows),
        "feedback_rows_exported": len(feedback_frame),
        "skipped_counts": skipped,
        "export_csv": str(export_path),
        "training_mode": "OFFLINE_CANDIDATE_ONLY",
        "live_model_modified": False,
        "privacy_note": "Export CSV contains symptom feature columns and confirmed diagnosis only; patient, visit, assignment and doctor identifiers are excluded.",
    }

    if len(feedback_frame):
        merged_path = output_dir / f"candidate_training_dataset_{stamp}.csv"
        merged = pd.concat([base, feedback_frame], ignore_index=True)
        merged.to_csv(merged_path, index=False)
        report["merged_candidate_dataset"] = str(merged_path)
    else:
        report["merged_candidate_dataset"] = None

    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))

    if not len(feedback_frame):
        print("No eligible doctor-confirmed feedback rows were available. No candidate model was trained.")
        return 0

    if args.export_only:
        print("Export-only mode: candidate training was not started.")
        return 0

    merged_path = Path(report["merged_candidate_dataset"])
    candidate_model = output_dir / f"sparse_symptom_feedback_candidate_{stamp}.joblib"
    candidate_validation = output_dir / f"sparse_symptom_feedback_candidate_validation_{stamp}.json"

    import subprocess
    command = [
        sys.executable,
        str(DEFAULT_TRAINER),
        "--dataset", str(merged_path),
        "--schema", str(schema_path),
        "--output", str(candidate_model),
        "--report", str(candidate_validation),
    ]
    print("Starting offline candidate training. The live model path will not be changed.")
    completed = subprocess.run(command, check=False)
    report["candidate_training_exit_code"] = completed.returncode
    report["candidate_model"] = str(candidate_model) if completed.returncode == 0 else None
    report["candidate_validation_report"] = str(candidate_validation) if completed.returncode == 0 else None
    report["live_model_modified"] = False

    baseline_report_path = BACKEND_ROOT / "ml" / "models" / "sparse_symptom_model.validation.json"
    if baseline_report_path.is_file():
        try:
            baseline = json.loads(baseline_report_path.read_text(encoding="utf-8"))
            report["baseline_reference_metrics"] = baseline.get("grouped_validation")
        except (OSError, json.JSONDecodeError):
            report["baseline_reference_metrics"] = None

    if completed.returncode == 0 and candidate_validation.is_file():
        candidate_report = json.loads(candidate_validation.read_text(encoding="utf-8"))
        report["candidate_metrics"] = candidate_report.get("grouped_validation")
        report["candidate_status"] = "TRAINED_NOT_DEPLOYED_REQUIRES_REVIEW"
    else:
        report["candidate_status"] = "NOT_TRAINED_OR_TRAINING_FAILED"
        report["candidate_note"] = (
            "The existing grouped-profile trainer may reject insufficient or ambiguous feedback data. "
            "Do not weaken those safeguards to force a model artifact."
        )

    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({
        "candidate_status": report["candidate_status"],
        "candidate_model": report.get("candidate_model"),
        "candidate_validation_report": report.get("candidate_validation_report"),
        "live_model_modified": False,
        "report": str(report_path),
    }, indent=2))
    return completed.returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"FEEDBACK LEARNING EXPORT FAILED: {exc}") from exc
