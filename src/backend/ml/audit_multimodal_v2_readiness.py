#!/usr/bin/env python3
"""Read-only readiness audit for IntelliTriage multimodal V2 Phases 2 and 3.

This script never changes a review sheet, approves clinical data, or trains a model.
It reports which rows still require a human/clinical decision and whether the final
Phase 2 dataset and Phase 3 candidate artifact exist.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ML_ROOT = Path(__file__).resolve().parent
DATA_ROOT = ML_ROOT / "data" / "multimodal_v2"
REVIEW_ROOT = DATA_ROOT / "phase2_review"
REPORT_ROOT = ML_ROOT / "reports" / "multimodal_v2"

SHEETS = {
    "temperature_unit_review.csv": {
        "status_column": "review_status",
        "accepted": {"approved", "excluded"},
        "rows_expected": 196,
    },
    "chief_complaint_symptom_review.csv": {
        "status_column": "review_status",
        "accepted": {"approved", "no_mappable_symptom", "excluded"},
        "rows_expected": 179,
    },
    "inherited_symptom_feature_review.csv": {
        "status_column": "review_status",
        "accepted": {"approved", "excluded"},
        "rows_expected": 126,
    },
    "icd_disease_code_mapping_review.csv": {
        "status_column": "review_status",
        "accepted": {"approved_for_research", "excluded"},
        "rows_expected": 288,
    },
    "diagnosis_encounter_target_review.csv": {
        "status_column": "target_role",
        "accepted": {"primary_target", "secondary_only", "exclude"},
        "rows_expected": 544,
    },
}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def audit_sheet(filename: str, config: dict[str, Any]) -> dict[str, Any]:
    path = REVIEW_ROOT / filename
    if not path.is_file():
        return {"file": filename, "exists": False, "rows": 0, "pending_rows": config["rows_expected"], "status": "MISSING"}

    rows = read_rows(path)
    status_col = config["status_column"]
    accepted = config["accepted"]
    pending = 0
    status_counts: dict[str, int] = {}
    missing_reviewer = 0
    for row in rows:
        status = (row.get(status_col) or "").strip().lower()
        status_counts[status or "blank"] = status_counts.get(status or "blank", 0) + 1
        if status not in accepted:
            pending += 1
        if not (row.get("reviewed_by") or "").strip() or not (row.get("reviewed_at") or "").strip():
            missing_reviewer += 1

    expected = config["rows_expected"]
    count_mismatch = len(rows) != expected
    return {
        "file": filename,
        "exists": True,
        "rows": len(rows),
        "expected_rows_from_last_review_pack": expected,
        "count_mismatch": count_mismatch,
        "status_column": status_col,
        "status_counts": status_counts,
        "pending_rows": pending + (abs(expected - len(rows)) if count_mismatch else 0),
        "rows_missing_reviewer_metadata": missing_reviewer,
        "status": "REVIEW_REQUIRED" if pending or count_mismatch else "STATUSES_COMPLETE_REQUIRES_FINALIZER_VALIDATION",
    }


def main() -> int:
    sheets = [audit_sheet(name, config) for name, config in SHEETS.items()]
    pending_total = sum(item.get("pending_rows", 0) for item in sheets)
    missing_reviewer_total = sum(item.get("rows_missing_reviewer_metadata", 0) for item in sheets)
    final_dataset = DATA_ROOT / "multimodal_v2_training.csv"
    final_audit = DATA_ROOT / "multimodal_v2_training_audit.json"
    candidate = ML_ROOT / "models" / "multimodal_v2" / "intellitriage_multimodal_v2_candidate.joblib"
    pilot = ML_ROOT / "models" / "multimodal_v2_pilot" / "intellitriage_multimodal_v2_pilot.joblib"

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase2_review_sheets": sheets,
        "phase2_pending_review_rows": pending_total,
        "phase2_rows_missing_reviewer_metadata": missing_reviewer_total,
        "phase2_final_dataset_exists": final_dataset.is_file(),
        "phase2_final_audit_exists": final_audit.is_file(),
        "phase3_full_v2_candidate_exists": candidate.is_file(),
        "phase3_limited_pilot_exists": pilot.is_file(),
        "development_gate": "BLOCKED_PENDING_PHASE2_REVIEW" if pending_total or missing_reviewer_total or not final_dataset.is_file() else "READY_FOR_PHASE3_VALIDATION",
        "safety_notes": [
            "This audit is read-only and does not approve clinical reviews.",
            "A review status must be supported by evidence and a named reviewer.",
            "The limited pilot is not the full V2 candidate.",
            "Do not claim full V2 training completed until the final reviewed dataset and full candidate report exist.",
        ],
    }
    out = REPORT_ROOT / "phase2_phase3_readiness_audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("INTELLITRIAGE MULTIMODAL V2 READINESS")
    for item in sheets:
        print(f"{item['file']}: rows={item.get('rows', 0)} pending={item.get('pending_rows', 0)} status={item['status']}")
    print(f"Phase 2 pending review rows: {pending_total}")
    print(f"Rows missing reviewer metadata: {missing_reviewer_total}")
    print(f"Final V2 dataset exists: {final_dataset.is_file()}")
    print(f"Full V2 candidate exists: {candidate.is_file()}")
    print(f"Limited pilot exists: {pilot.is_file()}")
    print(f"Development gate: {report['development_gate']}")
    print(f"Report: {out}")
    # Audit itself succeeds even when the gate is blocked; callers inspect the report/status.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
