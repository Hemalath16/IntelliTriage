#!/usr/bin/env python3
"""Export exact-snapshot doctor feedback for a future offline candidate model.

Adds a keyed, stable patient_group_id for patient-grouped evaluation. Direct patient,
visit, assignment and doctor identifiers are never written to the export. No model is
trained or modified by this script.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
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
MAPPING_TEMPLATE = BACKEND_ROOT / "ml" / "data" / "feedback_learning" / "feedback_diagnosis_mapping_review.csv"
VALID_FEEDBACK = {"CORRECT", "PARTIALLY_CORRECT", "INCORRECT"}


def fetch_all(client, table: str, columns: str, page_size: int = 500) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        result = (client.table(table).select(columns).order("created_at").range(offset, offset + page_size - 1).execute())
        page = result.data or []
        rows.extend(page)
        if len(page) < page_size:
            break
        offset += page_size
    return rows


def fetch_by_ids(client, table: str, columns: str, id_column: str, values: list[str]) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    for start in range(0, len(values), 100):
        batch = values[start:start + 100]
        result = client.table(table).select(columns).in_(id_column, batch).execute()
        for row in result.data or []:
            key = str(row.get(id_column) or row.get("id") or "")
            if key:
                output[key] = row
    return output


def compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def patient_group_id(patient_id: str, salt: str) -> str:
    # HMAC prevents a plain hash of a UUID from being trivially matched across datasets.
    digest = hmac.new(salt.encode("utf-8"), patient_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return "ptg_" + digest[:32]


def write_mapping_template(diagnoses: set[str]) -> None:
    MAPPING_TEMPLATE.parent.mkdir(parents=True, exist_ok=True)
    if MAPPING_TEMPLATE.exists():
        return
    columns = ["confirmed_diagnosis_key", "confirmed_diagnosis_example", "canonical_disease_id", "canonical_disease_name", "mapping_source_reference", "review_status", "reviewed_by", "reviewed_at", "notes"]
    with MAPPING_TEMPLATE.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for diagnosis in sorted(diagnoses, key=str.casefold):
            writer.writerow({
                "confirmed_diagnosis_key": diagnosis.strip().casefold(),
                "confirmed_diagnosis_example": diagnosis,
                "canonical_disease_id": "",
                "canonical_disease_name": "",
                "mapping_source_reference": "",
                "review_status": "needs_review",
                "reviewed_by": "",
                "reviewed_at": "",
                "notes": "Map only after terminology/clinical review. Do not infer from the predicted label.",
            })


def main() -> int:
    parser = argparse.ArgumentParser(description="Export doctor feedback with immutable prediction snapshot; never trains the live model.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    load_dotenv(PROJECT_ROOT / ".env", override=True)
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    group_salt = os.getenv("INTELLITRIAGE_FEEDBACK_GROUP_SALT")
    if not supabase_url or not service_key:
        raise RuntimeError(f"SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in {PROJECT_ROOT / '.env'}")
    if not group_salt or len(group_salt) < 32:
        raise RuntimeError("INTELLITRIAGE_FEEDBACK_GROUP_SALT must be a private random value of at least 32 characters in the root .env")

    client = create_client(supabase_url, service_key)
    feedback = fetch_all(client, "disease_prediction_feedback", "id, prediction_result_id, patient_id, visit_id, assignment_id, doctor_user_id, model_version, feedback_status, confirmed_diagnosis, created_at")
    prediction_ids = sorted({str(r["prediction_result_id"]) for r in feedback if r.get("prediction_result_id")})
    assignment_ids = sorted({str(r["assignment_id"]) for r in feedback if r.get("assignment_id")})
    doctor_ids = sorted({str(r["doctor_user_id"]) for r in feedback if r.get("doctor_user_id")})

    predictions = fetch_by_ids(client, "disease_prediction_demo_results", "id, patient_id, visit_id, model_version, feature_schema_version, prediction_output, input_snapshot, input_snapshot_version", "id", prediction_ids) if prediction_ids else {}
    assignments = fetch_by_ids(client, "doctor_assignments", "id, patient_id, visit_id, doctor_user_id, assignment_status, prediction_result_id", "id", assignment_ids) if assignment_ids else {}
    doctors = fetch_by_ids(client, "staff_profiles", "user_id, role, approval_status", "user_id", doctor_ids) if doctor_ids else {}

    skipped = {"unsupported_feedback_status": 0, "missing_confirmed_diagnosis": 0, "missing_prediction_id": 0, "missing_prediction_record": 0, "missing_snapshot": 0, "model_version_mismatch": 0, "assignment_prediction_mismatch": 0, "patient_visit_mismatch": 0, "missing_recognized_symptoms": 0, "doctor_not_approved": 0, "assignment_not_accepted": 0}
    rows: list[dict[str, Any]] = []
    diagnosis_labels: set[str] = set()

    for item in feedback:
        status = str(item.get("feedback_status") or "").upper()
        if status not in VALID_FEEDBACK:
            skipped["unsupported_feedback_status"] += 1; continue
        diagnosis = str(item.get("confirmed_diagnosis") or "").strip()
        if not diagnosis:
            skipped["missing_confirmed_diagnosis"] += 1; continue
        prediction_id = str(item.get("prediction_result_id") or "")
        assignment_id = str(item.get("assignment_id") or "")
        if not prediction_id:
            skipped["missing_prediction_id"] += 1; continue
        pred = predictions.get(prediction_id)
        if not pred:
            skipped["missing_prediction_record"] += 1; continue
        assignment = assignments.get(assignment_id)
        if not assignment or str(assignment.get("prediction_result_id") or "") != prediction_id:
            skipped["assignment_prediction_mismatch"] += 1; continue
        if assignment.get("assignment_status") not in {"ACCEPTED", "COMPLETED"}:
            skipped["assignment_not_accepted"] += 1; continue
        doctor = doctors.get(str(item.get("doctor_user_id") or ""))
        if not doctor or str(doctor.get("role", "")).lower() != "doctor" or str(doctor.get("approval_status", "")).lower() != "approved":
            skipped["doctor_not_approved"] += 1; continue
        if (
            str(pred.get("patient_id")) != str(item.get("patient_id"))
            or str(pred.get("visit_id")) != str(item.get("visit_id"))
            or str(assignment.get("patient_id")) != str(item.get("patient_id"))
            or str(assignment.get("visit_id")) != str(item.get("visit_id"))
            or str(assignment.get("doctor_user_id")) != str(item.get("doctor_user_id"))
        ):
            skipped["patient_visit_mismatch"] += 1; continue
        snapshot = pred.get("input_snapshot")
        if not isinstance(snapshot, dict):
            skipped["missing_snapshot"] += 1; continue
        if not pred.get("model_version") or str(pred.get("model_version")) != str(item.get("model_version") or ""):
            skipped["model_version_mismatch"] += 1; continue
        derived = snapshot.get("derived_model_features") or {}
        recognized = derived.get("recognized_symptoms")
        if not isinstance(recognized, list) or not recognized:
            skipped["missing_recognized_symptoms"] += 1; continue

        diagnosis_labels.add(diagnosis)
        rows.append({
            "patient_group_id": patient_group_id(str(item["patient_id"]), group_salt),
            "feedback_status": status,
            "confirmed_diagnosis": diagnosis,
            "confirmed_diagnosis_key": diagnosis.casefold().strip(),
            "model_version": pred.get("model_version") or "",
            "feature_schema_version": pred.get("feature_schema_version") or "",
            "input_snapshot_version": pred.get("input_snapshot_version") or snapshot.get("snapshot_version") or "",
            "recognized_symptoms_json": compact(recognized),
            "reported_symptoms_json": compact((snapshot.get("model_inputs") or {}).get("reported_symptom_names") or []),
            "prediction_output_json": compact(pred.get("prediction_output") or []),
            "feedback_recorded_at": item.get("created_at") or "",
        })

    write_mapping_template(diagnosis_labels)
    out_dir = Path(args.output_dir).expanduser().resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    csv_path = out_dir / f"doctor_feedback_snapshot_export_v2_{stamp}.csv"
    report_path = out_dir / f"doctor_feedback_snapshot_export_v2_report_{stamp}.json"
    columns = ["patient_group_id", "feedback_status", "confirmed_diagnosis", "confirmed_diagnosis_key", "model_version", "feature_schema_version", "input_snapshot_version", "recognized_symptoms_json", "reported_symptoms_json", "prediction_output_json", "feedback_recorded_at"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns); writer.writeheader(); writer.writerows(rows)

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "feedback_records_read": len(feedback),
        "prediction_records_looked_up": len(predictions),
        "assignment_records_looked_up": len(assignments),
        "approved_doctor_profiles_looked_up": len(doctors),
        "eligible_export_rows": len(rows),
        "distinct_patient_groups": len({r["patient_group_id"] for r in rows}),
        "distinct_confirmed_diagnoses": len(diagnosis_labels),
        "skipped_counts": skipped,
        "csv_path": str(csv_path),
        "diagnosis_mapping_template": str(MAPPING_TEMPLATE),
        "training_status": "NOT_TRAINING_READY" if not rows else "REQUIRES_DIAGNOSIS_CANONICAL_MAPPING_AND_RESEARCH_REVIEW",
        "live_model_modified": False,
        "clinical_use_approved": False,
        "privacy_notes": [
            "Direct patient, visit, assignment and doctor IDs are not exported.",
            "patient_group_id is a stable HMAC pseudonym; protect the salt and exported file.",
            "Only exact prediction-time recognized symptoms are exported; no mutable visit rows are read.",
            "Doctor feedback is a research label candidate, not automatic clinical ground truth.",
            "No model is trained or deployed by this exporter.",
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not rows:
        print("NO DOCTOR FEEDBACK EXISTS YET. EXPORT COMPLETED WITH ZERO ROWS; NO CANDIDATE WAS TRAINED.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"FEEDBACK SNAPSHOT EXPORT FAILED: {exc}") from exc
