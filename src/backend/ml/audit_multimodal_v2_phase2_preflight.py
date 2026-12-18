#!/usr/bin/env python3
"""Read-only detailed preflight for IntelliTriage Multimodal V2 Phase 2 reviews.

Reads the five human-review CSVs and their source staging files. It does not edit,
approve, exclude, finalize, or train anything. It writes a JSON summary and a CSV
issue list under ml/reports/multimodal_v2/.
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ML_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = ML_ROOT.parent
DATA_ROOT = ML_ROOT / "data" / "multimodal_v2"
REVIEW_ROOT = DATA_ROOT / "phase2_review"
STAGING = DATA_ROOT / "import_staging"
FEATURES_PATH = STAGING / "mimic_iv_ed_v2_encounter_features_staging.csv"
DIAGNOSES_PATH = STAGING / "mimic_iv_ed_v2_diagnosis_labels_staging.csv"
LEGACY_SCHEMA_PATH = ML_ROOT / "disease_feature_schema.json"
REPORT_ROOT = ML_ROOT / "reports" / "multimodal_v2"
JSON_REPORT = REPORT_ROOT / "phase2_review_preflight.json"
ISSUES_CSV = REPORT_ROOT / "phase2_review_issues.csv"

SHEETS = {
    "temperature_unit_review.csv": {"status_column": "review_status", "accepted": {"approved", "excluded"}},
    "chief_complaint_symptom_review.csv": {"status_column": "review_status", "accepted": {"approved", "no_mappable_symptom", "excluded"}},
    "inherited_symptom_feature_review.csv": {"status_column": "review_status", "accepted": {"approved", "excluded"}},
    "icd_disease_code_mapping_review.csv": {"status_column": "review_status", "accepted": {"approved_for_research", "excluded"}},
    "diagnosis_encounter_target_review.csv": {"status_column": "target_role", "accepted": {"primary_target", "secondary_only", "exclude"}},
}


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def norm_phrase(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).casefold()


def metadata_problems(row: dict[str, str]) -> list[str]:
    problems: list[str] = []
    if not (row.get("reviewed_by") or "").strip():
        problems.append("reviewed_by is blank")
    reviewed_at = (row.get("reviewed_at") or "").strip()
    if not reviewed_at:
        problems.append("reviewed_at is blank")
    else:
        try:
            date.fromisoformat(reviewed_at)
        except ValueError:
            problems.append("reviewed_at must be a real date in YYYY-MM-DD format")
    return problems


def add_issue(issues: list[dict[str, Any]], filename: str, row_num: int | str, key: str, message: str) -> None:
    issues.append({"file": filename, "csv_row": row_num, "record_key": key, "issue": message})


def main() -> int:
    try:
        features = read_csv(FEATURES_PATH)
        diagnoses = read_csv(DIAGNOSES_PATH)
        legacy_schema = json.loads(LEGACY_SCHEMA_PATH.read_text(encoding="utf-8"))
        raw_symptoms = [
            item for item in legacy_schema.get("input_features", [])
            if isinstance(item, dict) and item.get("input_source") == "visit_symptoms_or_clinical_observations"
        ]
        expected_symptoms = {str(item.get("dataset_column", "")) for item in raw_symptoms}
        if len(raw_symptoms) != 126 or "" in expected_symptoms or len(expected_symptoms) != 126:
            raise ValueError("Legacy schema does not contain exactly 126 unique symptom features.")
    except Exception as exc:
        print(f"PREFLIGHT COULD NOT START: {exc}")
        return 2

    issues: list[dict[str, Any]] = []
    summaries: dict[str, Any] = {}
    sheet_rows: dict[str, list[dict[str, str]]] = {}

    # Load every review sheet and report missing files/headers/counts.
    for filename, config in SHEETS.items():
        path = REVIEW_ROOT / filename
        if not path.is_file():
            add_issue(issues, filename, "", "", "Review file is missing")
            summaries[filename] = {"exists": False, "rows": 0, "pending_rows": 0, "missing_reviewer_rows": 0}
            sheet_rows[filename] = []
            continue
        rows = read_csv(path)
        sheet_rows[filename] = rows
        status_col = config["status_column"]
        pending = sum((row.get(status_col) or "").strip() not in config["accepted"] for row in rows)
        missing_meta = sum(bool(metadata_problems(row)) for row in rows)
        summaries[filename] = {
            "exists": True,
            "rows": len(rows),
            "pending_rows": pending,
            "rows_missing_reviewer_metadata": missing_meta,
            "status_counts": dict(Counter((row.get(status_col) or "(blank)").strip() for row in rows)),
        }

    # 1) Inherited symptom feature review.
    fname = "inherited_symptom_feature_review.csv"
    rows = sheet_rows[fname]
    by_feature: dict[str, tuple[int, dict[str, str]]] = {}
    canonical_to_feature: dict[str, str] = {}
    for row_num, row in enumerate(rows, start=2):
        name = (row.get("legacy_dataset_column") or "").strip()
        key = name or f"row-{row_num}"
        if not name or name in by_feature:
            add_issue(issues, fname, row_num, key, "legacy_dataset_column is blank or duplicated")
        else:
            by_feature[name] = (row_num, row)
        status = (row.get("review_status") or "").strip().lower()
        if status not in {"approved", "excluded"}:
            add_issue(issues, fname, row_num, key, f"review_status is unresolved/invalid: {status or '(blank)'}")
        if not (row.get("clinical_review_basis") or "").strip():
            add_issue(issues, fname, row_num, key, "clinical_review_basis is required")
        for problem in metadata_problems(row):
            add_issue(issues, fname, row_num, key, problem)
        canonical = (row.get("approved_canonical_symptom_key") or "").strip()
        if status == "approved":
            if not (row.get("reviewed_definition") or "").strip():
                add_issue(issues, fname, row_num, key, "approved feature requires reviewed_definition")
            if not canonical:
                add_issue(issues, fname, row_num, key, "approved feature requires approved_canonical_symptom_key")
            elif canonical in canonical_to_feature:
                add_issue(issues, fname, row_num, key, f"canonical key duplicates {canonical_to_feature[canonical]}: {canonical}")
            else:
                canonical_to_feature[canonical] = name
        elif status == "excluded" and canonical:
            add_issue(issues, fname, row_num, key, "excluded feature must leave approved_canonical_symptom_key blank")

    if len(rows) != 126:
        add_issue(issues, fname, "", "", f"Expected 126 rows; found {len(rows)}")
    for missing in sorted(expected_symptoms - set(by_feature)):
        add_issue(issues, fname, "", missing, "Expected inherited feature is missing from review sheet")
    for extra in sorted(set(by_feature) - expected_symptoms):
        add_issue(issues, fname, by_feature[extra][0], extra, "Feature is not present in the inherited schema")

    approved_keys = set(canonical_to_feature)

    # 2) Complaint phrase review.
    fname = "chief_complaint_symptom_review.csv"
    rows = sheet_rows[fname]
    expected_phrases = {norm_phrase(row.get("chief_complaint_text", "")) for row in features if (row.get("chief_complaint_text") or "").strip()}
    seen_phrases: set[str] = set()
    for row_num, row in enumerate(rows, start=2):
        key = (row.get("normalized_phrase_key") or "").strip()
        label = (row.get("source_phrase_example") or key or f"row-{row_num}").strip()
        if not key or key in seen_phrases:
            add_issue(issues, fname, row_num, label, "normalized_phrase_key is blank or duplicated")
        seen_phrases.add(key)
        status = (row.get("review_status") or "").strip()
        if status not in {"approved", "no_mappable_symptom", "excluded"}:
            add_issue(issues, fname, row_num, label, f"review_status is unresolved/invalid: {status or '(blank)'}")
        if not (row.get("mapping_rationale") or "").strip():
            add_issue(issues, fname, row_num, label, "mapping_rationale is required")
        for problem in metadata_problems(row):
            add_issue(issues, fname, row_num, label, problem)
        if status in {"approved", "no_mappable_symptom", "excluded"}:
            raw_json = (row.get("canonical_symptom_keys_json") or "").strip()
            try:
                keys = json.loads(raw_json)
                if not isinstance(keys, list):
                    raise ValueError("must be a JSON array")
            except Exception as exc:
                add_issue(issues, fname, row_num, label, f"canonical_symptom_keys_json is invalid: {exc}")
                keys = []
            if status == "approved":
                if not keys:
                    add_issue(issues, fname, row_num, label, "approved phrase requires at least one symptom key")
                for symptom_key in keys:
                    if not isinstance(symptom_key, str) or symptom_key not in approved_keys:
                        add_issue(issues, fname, row_num, label, f"symptom key is not in approved feature list: {symptom_key!r}")
            elif keys:
                add_issue(issues, fname, row_num, label, "non-approved phrase decision must use an empty JSON array []")
    if seen_phrases != expected_phrases:
        for missing in sorted(expected_phrases - seen_phrases)[:50]:
            add_issue(issues, fname, "", missing, "Staging complaint phrase is missing from review sheet")
        for extra in sorted(seen_phrases - expected_phrases)[:50]:
            add_issue(issues, fname, "", extra, "Review phrase is not present in staging data")

    # 3) Per-row temperature review.
    fname = "temperature_unit_review.csv"
    rows = sheet_rows[fname]
    expected_temp_ids = {row.get("sample_id", "") for row in features if (row.get("temperature_source_value") or "").strip()}
    seen_temp_ids: set[str] = set()
    for row_num, row in enumerate(rows, start=2):
        sid = (row.get("sample_id") or "").strip()
        if not sid or sid in seen_temp_ids:
            add_issue(issues, fname, row_num, sid or f"row-{row_num}", "sample_id is blank or duplicated")
        seen_temp_ids.add(sid)
        status = (row.get("review_status") or "").strip()
        unit = (row.get("approved_source_unit") or "").strip().upper()
        if status not in {"approved", "excluded"}:
            add_issue(issues, fname, row_num, sid, f"review_status is unresolved/invalid: {status or '(blank)'}")
        for problem in metadata_problems(row):
            add_issue(issues, fname, row_num, sid, problem)
        if status == "approved":
            if unit not in {"F", "C"}:
                add_issue(issues, fname, row_num, sid, "approved_source_unit must be F or C")
            if not (row.get("unit_evidence_reference") or "").strip():
                add_issue(issues, fname, row_num, sid, "unit_evidence_reference is required for approved temperature")
        elif status == "excluded" and unit:
            add_issue(issues, fname, row_num, sid, "excluded temperature must leave approved_source_unit blank")
    if seen_temp_ids != expected_temp_ids:
        for missing in sorted(expected_temp_ids - seen_temp_ids)[:50]:
            add_issue(issues, fname, "", missing, "Temperature value in staging is missing a review decision")
        for extra in sorted(seen_temp_ids - expected_temp_ids)[:50]:
            add_issue(issues, fname, "", extra, "Temperature review sample_id is not present in staging")

    # 4) ICD system/code map.
    fname = "icd_disease_code_mapping_review.csv"
    rows = sheet_rows[fname]
    expected_codes = {
        ((row.get("source_diagnosis_code_system") or "").strip(), (row.get("source_diagnosis_code") or "").strip())
        for row in diagnoses
        if (row.get("source_diagnosis_code_system") or "").strip() and (row.get("source_diagnosis_code") or "").strip()
    }
    code_map: dict[tuple[str, str], dict[str, str]] = {}
    for row_num, row in enumerate(rows, start=2):
        pair = ((row.get("source_code_system") or "").strip(), (row.get("source_code") or "").strip())
        label = f"{pair[0]}:{pair[1]}"
        if not all(pair) or pair in code_map:
            add_issue(issues, fname, row_num, label, "code system/code is blank or duplicated")
        code_map[pair] = row
        status = (row.get("review_status") or "").strip()
        if status not in {"approved_for_research", "excluded"}:
            add_issue(issues, fname, row_num, label, f"review_status is unresolved/invalid: {status or '(blank)'}")
        for problem in metadata_problems(row):
            add_issue(issues, fname, row_num, label, problem)
        if not (row.get("mapping_source_reference") or "").strip():
            add_issue(issues, fname, row_num, label, "mapping_source_reference is required")
        if status == "approved_for_research":
            if not (row.get("canonical_disease_id") or "").strip():
                add_issue(issues, fname, row_num, label, "approved mapping requires canonical_disease_id")
            if not (row.get("canonical_disease_name") or "").strip():
                add_issue(issues, fname, row_num, label, "approved mapping requires canonical_disease_name")
    if set(code_map) != expected_codes:
        for pair in sorted(expected_codes - set(code_map))[:50]:
            add_issue(issues, fname, "", f"{pair[0]}:{pair[1]}", "Diagnosis code pair is missing from ICD review")
        for pair in sorted(set(code_map) - expected_codes)[:50]:
            add_issue(issues, fname, "", f"{pair[0]}:{pair[1]}", "ICD review code pair is not present in staging")

    # 5) Encounter-specific diagnosis target role decisions.
    fname = "diagnosis_encounter_target_review.csv"
    rows = sheet_rows[fname]
    expected_roles = {
        ((row.get("source_encounter_id") or "").strip(),
         (row.get("source_diagnosis_code_system") or "").strip(),
         (row.get("source_diagnosis_code") or "").strip())
        for row in diagnoses
    }
    role_map: dict[tuple[str, str, str], dict[str, str]] = {}
    roles_by_encounter: dict[str, list[tuple[int, dict[str, str]]]] = defaultdict(list)
    for row_num, row in enumerate(rows, start=2):
        enc = (row.get("source_encounter_id") or "").strip()
        system = (row.get("source_code_system") or "").strip()
        code = (row.get("source_code") or "").strip()
        key = (enc, system, code)
        label = f"encounter={enc} {system}:{code}"
        if not all(key) or key in role_map:
            add_issue(issues, fname, row_num, label, "encounter/code key is blank or duplicated")
        role_map[key] = row
        roles_by_encounter[enc].append((row_num, row))
        role = (row.get("target_role") or "").strip()
        if role not in {"primary_target", "secondary_only", "exclude"}:
            add_issue(issues, fname, row_num, label, f"target_role is unresolved/invalid: {role or '(blank)'}")
        if not (row.get("role_rationale") or "").strip():
            add_issue(issues, fname, row_num, label, "role_rationale is required")
        for problem in metadata_problems(row):
            add_issue(issues, fname, row_num, label, problem)
        mapping = code_map.get((system, code))
        if mapping is None:
            add_issue(issues, fname, row_num, label, "code is missing from ICD mapping review")
        elif role == "primary_target" and mapping.get("review_status") != "approved_for_research":
            add_issue(issues, fname, row_num, label, "primary target requires approved_for_research ICD mapping")

    if set(role_map) != expected_roles:
        for key in sorted(expected_roles - set(role_map))[:50]:
            add_issue(issues, fname, "", f"{key[0]} {key[1]}:{key[2]}", "Staging diagnosis row is missing a target-role decision")
        for key in sorted(set(role_map) - expected_roles)[:50]:
            add_issue(issues, fname, "", f"{key[0]} {key[1]}:{key[2]}", "Target-role decision does not match a staging diagnosis row")

    for encounter, items in roles_by_encounter.items():
        roles = [(r.get("target_role") or "").strip() for _, r in items]
        if any(role not in {"primary_target", "secondary_only", "exclude"} for role in roles):
            continue  # unresolved row already reported above
        primary_count = roles.count("primary_target")
        if primary_count == 0 and not all(role == "exclude" for role in roles):
            add_issue(issues, fname, ";".join(str(n) for n, _ in items), encounter, "Choose exactly one primary_target or mark every diagnosis row exclude")
        elif primary_count > 1:
            add_issue(issues, fname, ";".join(str(n) for n, _ in items), encounter, f"Found {primary_count} primary_target rows; exactly one is allowed")

    # Summaries and outputs.
    for filename, summary in summaries.items():
        summary["issue_count"] = sum(1 for item in issues if item["file"] == filename)
    total_pending = sum(int(summary.get("pending_rows", 0)) for summary in summaries.values())
    missing_meta_total = sum(int(summary.get("rows_missing_reviewer_metadata", 0)) for summary in summaries.values())
    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "read_only": True,
        "review_sheets": summaries,
        "total_review_rows": sum(int(x.get("rows", 0)) for x in summaries.values()),
        "pending_review_rows": total_pending,
        "rows_missing_reviewer_metadata": missing_meta_total,
        "issue_count": len(issues),
        "ready_for_finalize": len(issues) == 0,
        "issue_file": str(ISSUES_CSV),
        "safety_note": "This preflight never decides clinical meaning, assigns reviewer identity, approves/excludes rows, finalizes a dataset, or trains a model.",
    }
    REPORT_ROOT.mkdir(parents=True, exist_ok=True)
    JSON_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with ISSUES_CSV.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "csv_row", "record_key", "issue"])
        writer.writeheader()
        writer.writerows(issues)

    print("INTELLITRIAGE MULTIMODAL V2 PHASE 2 REVIEW PREFLIGHT")
    for filename, summary in summaries.items():
        print(
            f"{filename}: rows={summary.get('rows', 0)} "
            f"pending={summary.get('pending_rows', 0)} "
            f"missing_reviewer_metadata={summary.get('rows_missing_reviewer_metadata', 0)} "
            f"issues={summary.get('issue_count', 0)}"
        )
    print(f"Total review rows: {report['total_review_rows']}")
    print(f"Pending rows: {total_pending}")
    print(f"Rows missing reviewer metadata: {missing_meta_total}")
    print(f"Detailed issues: {len(issues)}")
    print(f"Ready for finalization: {report['ready_for_finalize']}")
    print(f"JSON report: {JSON_REPORT}")
    print(f"Issue CSV: {ISSUES_CSV}")
    return 0 if report["ready_for_finalize"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
