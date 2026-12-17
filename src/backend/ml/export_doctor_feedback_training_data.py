"""Export doctor feedback against its immutable prediction-time input snapshot.

The export is an offline review/evaluation dataset, not a ready-to-train matrix.
It intentionally does not rebuild features from mutable current visit records and
does not turn undocumented symptoms into negative (zero) features.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase import create_client

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent.parent
DEFAULT_OUTPUT_DIR = BACKEND_ROOT / "ml" / "models" / "feedback_snapshot_exports"
VALID_FEEDBACK = {"CORRECT", "PARTIALLY_CORRECT", "INCORRECT"}


def fetch_all(client, table: str, columns: str, page_size: int = 500) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        result = (
            client.table(table)
            .select(columns)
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


def fetch_by_ids(client, table: str, columns: str, id_column: str, values: list[str]) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    batch_size = 100
    for start in range(0, len(values), batch_size):
        batch = values[start:start + batch_size]
        result = (
            client.table(table)
            .select(columns)
            .in_(id_column, batch)
            .execute()
        )
        for row in result.data or []:
            key = str(row.get(id_column) or row.get("id") or "")
            if key:
                output[key] = row
    return output


def json_compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export doctor feedback with the exact immutable prediction-time snapshot. No model is retrained."
    )
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    # The repository uses one shared .env at the project root.
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not service_key:
        raise RuntimeError(
            f"SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in {PROJECT_ROOT / '.env'}"
        )

    client = create_client(supabase_url, service_key)

    feedback_rows = fetch_all(
        client,
        "disease_prediction_feedback",
        "id, prediction_result_id, patient_id, visit_id, assignment_id, doctor_user_id, "
        "model_version, feedback_status, confirmed_diagnosis, created_at",
    )
    prediction_ids = sorted({
        str(row["prediction_result_id"])
        for row in feedback_rows
        if row.get("prediction_result_id")
    })
    assignment_ids = sorted({
        str(row["assignment_id"])
        for row in feedback_rows
        if row.get("assignment_id")
    })

    predictions = fetch_by_ids(
        client,
        "disease_prediction_demo_results",
        "id, patient_id, visit_id, model_version, feature_schema_version, "
        "prediction_output, input_snapshot, input_snapshot_version",
        "id",
        prediction_ids,
    ) if prediction_ids else {}

    assignments = fetch_by_ids(
        client,
        "doctor_assignments",
        "id, patient_id, visit_id, doctor_user_id, prediction_result_id",
        "id",
        assignment_ids,
    ) if assignment_ids else {}

    skipped = {
        "unsupported_feedback_status": 0,
        "missing_confirmed_diagnosis": 0,
        "missing_prediction_id": 0,
        "missing_prediction_record": 0,
        "missing_snapshot": 0,
        "snapshot_model_version_mismatch": 0,
        "assignment_prediction_mismatch": 0,
        "patient_visit_mismatch": 0,
        "missing_reported_symptoms": 0,
    }
    export_rows: list[dict[str, Any]] = []

    for feedback in feedback_rows:
        status = str(feedback.get("feedback_status") or "").upper()
        if status not in VALID_FEEDBACK:
            skipped["unsupported_feedback_status"] += 1
            continue

        diagnosis = str(feedback.get("confirmed_diagnosis") or "").strip()
        if not diagnosis:
            skipped["missing_confirmed_diagnosis"] += 1
            continue

        prediction_id = str(feedback.get("prediction_result_id") or "")
        assignment_id = str(feedback.get("assignment_id") or "")
        if not prediction_id:
            skipped["missing_prediction_id"] += 1
            continue

        prediction = predictions.get(prediction_id)
        if not prediction:
            skipped["missing_prediction_record"] += 1
            continue

        assignment = assignments.get(assignment_id)
        if (
            not assignment
            or str(assignment.get("prediction_result_id") or "") != prediction_id
        ):
            skipped["assignment_prediction_mismatch"] += 1
            continue

        if (
            str(prediction.get("patient_id")) != str(feedback.get("patient_id"))
            or str(prediction.get("visit_id")) != str(feedback.get("visit_id"))
            or str(assignment.get("patient_id")) != str(feedback.get("patient_id"))
            or str(assignment.get("visit_id")) != str(feedback.get("visit_id"))
            or str(assignment.get("doctor_user_id")) != str(feedback.get("doctor_user_id"))
        ):
            skipped["patient_visit_mismatch"] += 1
            continue

        snapshot = prediction.get("input_snapshot")
        if not isinstance(snapshot, dict):
            skipped["missing_snapshot"] += 1
            continue

        snapshot_model_version = str(prediction.get("model_version") or "")
        if (
            not snapshot_model_version
            or snapshot_model_version != str(feedback.get("model_version") or "")
        ):
            skipped["snapshot_model_version_mismatch"] += 1
            continue

        model_inputs = snapshot.get("model_inputs")
        if not isinstance(model_inputs, dict):
            skipped["missing_snapshot"] += 1
            continue

        symptom_names = model_inputs.get("reported_symptom_names")
        if not isinstance(symptom_names, list) or not symptom_names:
            skipped["missing_reported_symptoms"] += 1
            continue

        # Do not export direct patient/visit/assignment/doctor identifiers,
        # free-text chief complaint, or mutable current visit symptom rows.
        export_rows.append({
            "feedback_status": status,
            "confirmed_diagnosis": diagnosis,
            "model_version": snapshot_model_version,
            "feature_schema_version": prediction.get("feature_schema_version") or "",
            "input_snapshot_version": prediction.get("input_snapshot_version") or snapshot.get("snapshot_version") or "",
            "reported_symptom_names_json": json_compact(symptom_names),
            "recognized_symptoms_json": json_compact(
                snapshot.get("derived_model_features", {}).get("recognized_symptoms", [])
            ),
            "unmapped_symptoms_json": json_compact(
                snapshot.get("derived_model_features", {}).get("unmapped_symptoms", [])
            ),
            "prediction_output_json": json_compact(prediction.get("prediction_output") or []),
            "feedback_recorded_at": feedback.get("created_at") or "",
        })

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    csv_path = output_dir / f"doctor_feedback_snapshot_export_{stamp}.csv"
    report_path = output_dir / f"doctor_feedback_snapshot_export_report_{stamp}.json"

    columns = [
        "feedback_status",
        "confirmed_diagnosis",
        "model_version",
        "feature_schema_version",
        "input_snapshot_version",
        "reported_symptom_names_json",
        "recognized_symptoms_json",
        "unmapped_symptoms_json",
        "prediction_output_json",
        "feedback_recorded_at",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(export_rows)

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "feedback_records_read": len(feedback_rows),
        "prediction_records_looked_up": len(predictions),
        "assignment_records_looked_up": len(assignments),
        "eligible_export_rows": len(export_rows),
        "skipped_counts": skipped,
        "csv_path": str(csv_path),
        "training_status": "NOT_TRAINING_READY_REQUIRES_LABEL_NORMALIZATION_AND_RESEARCH_REVIEW",
        "live_model_modified": False,
        "privacy_and_data_quality_notes": [
            "Direct patient, visit, assignment and doctor identifiers are excluded from the export.",
            "Free-text chief complaint and current mutable visit symptom rows are not exported.",
            "Only symptoms recorded in the immutable prediction-time snapshot are exported.",
            "Unrecorded symptoms are not converted to negative values.",
            "Clinician-confirmed diagnosis text requires canonical label mapping and research review before training.",
            "This export does not train or replace any model.",
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("\nPHASE 4 FEEDBACK SNAPSHOT EXPORT COMPLETE. NO MODEL WAS RETRAINED.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"FEEDBACK SNAPSHOT EXPORT FAILED: {exc}") from exc
