#!/usr/bin/env python3
"""Build a limited-scope, research-only MIMIC-IV-ED Demo pilot dataset.

This is an explicit scope-reduced alternative to the full Phase 2 clinical-review
workflow. It does NOT mark symptom/complaint/ICD mappings as clinically approved.

Dataset policy:
- Use the first-listed (seq_num == 1) discharge code as an administrative target proxy.
  It is NOT asserted to be a clinician-confirmed or clinically adjudicated primary diagnosis.
- Keep the code system in the target ID: ICD-9-CM:CODE vs ICD-10-CM:CODE.
- Keep chief complaint as deidentified text input; do not infer 126 binary symptoms.
- Exclude temperature because row-level unit ambiguity has not been resolved.
- Exclude the inherited symptom columns, demographics and history pending separate review.
- Preserve all original staging and review CSV files unchanged.

Run from src/backend:
  python ml/build_multimodal_v2_pilot.py
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ML_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = ML_ROOT.parent
DATA_ROOT = ML_ROOT / "data" / "multimodal_v2"
STAGING = DATA_ROOT / "import_staging"
FEATURES_PATH = STAGING / "mimic_iv_ed_v2_encounter_features_staging.csv"
DIAGNOSES_PATH = STAGING / "mimic_iv_ed_v2_diagnosis_labels_staging.csv"
IMPORT_AUDIT_PATH = STAGING / "mimic_iv_ed_v2_import_audit.json"
OUTPUT_DIR = DATA_ROOT / "pilot"
OUTPUT_DATASET = OUTPUT_DIR / "mimic_iv_ed_v2_coded_proxy_pilot.csv"
OUTPUT_AUDIT = OUTPUT_DIR / "mimic_iv_ed_v2_coded_proxy_pilot_audit.json"

NUMERIC_FEATURES = [
    "heart_rate_bpm",
    "respiratory_rate_per_min",
    "oxygen_saturation_percent",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "pain_score_0_10",
]
OUTPUT_COLUMNS = [
    "sample_id", "patient_group_id", "dataset_source", "dataset_version",
    "source_encounter_id", "index_time", "chief_complaint_text",
    *NUMERIC_FEATURES,
    "target_code_id", "target_code_system", "target_code", "target_display",
    "label_source", "label_status", "target_selection_method",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Required staging file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def finite_numeric(value: str | None) -> str:
    if value is None or not str(value).strip():
        return ""
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(number):
        return ""
    return str(number)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a research-only MIMIC-IV-ED Demo code-proxy pilot dataset.")
    parser.add_argument("--force", action="store_true", help="Back up existing pilot outputs before replacing them.")
    args = parser.parse_args()
    try:
        features = read_csv(FEATURES_PATH)
        diagnoses = read_csv(DIAGNOSES_PATH)
        if not IMPORT_AUDIT_PATH.exists():
            raise FileNotFoundError(f"Importer audit not found: {IMPORT_AUDIT_PATH}")
        import_audit = json.loads(IMPORT_AUDIT_PATH.read_text(encoding="utf-8"))

        # Require the demo marker. Do not apply this workflow to an unconfirmed full dataset.
        source_blob = json.dumps({
            "dataset": import_audit.get("dataset"),
            "source_variant": import_audit.get("source_variant"),
            "source_files": import_audit.get("source_files", {}),
        }).casefold()
        if "demo" not in source_blob:
            raise ValueError(
                "The importer audit does not identify MIMIC-IV-ED Demo. Confirm the source/version and its access terms before using this pilot builder."
            )

        required_feature_cols = {
            "sample_id", "patient_group_id", "dataset_source", "dataset_version",
            "source_encounter_id", "index_time", "chief_complaint_text", *NUMERIC_FEATURES,
            "temperature_source_value", "temperature_unit_status",
        }
        if not features:
            raise ValueError("Encounter feature staging file is empty.")
        missing_f = sorted(required_feature_cols - set(features[0]))
        if missing_f:
            raise ValueError("Encounter staging file missing columns: " + ", ".join(missing_f))

        required_diagnosis_cols = {
            "sample_id", "patient_group_id", "source_encounter_id",
            "source_diagnosis_code", "source_diagnosis_code_system",
            "source_diagnosis_display", "source_diagnosis_sequence_number",
        }
        if not diagnoses:
            raise ValueError("Diagnosis staging file is empty.")
        missing_d = sorted(required_diagnosis_cols - set(diagnoses[0]))
        if missing_d:
            raise ValueError("Diagnosis staging file missing columns: " + ", ".join(missing_d))

        feature_by_encounter: dict[str, dict[str, str]] = {}
        for row in features:
            enc = (row.get("source_encounter_id") or "").strip()
            if not enc:
                continue
            if enc in feature_by_encounter:
                raise ValueError(f"Duplicate encounter feature row: {enc}")
            feature_by_encounter[enc] = row

        diagnoses_by_encounter: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in diagnoses:
            enc = (row.get("source_encounter_id") or "").strip()
            if enc:
                diagnoses_by_encounter[enc].append(row)

        pilot_rows: list[dict[str, str]] = []
        exclusion_reasons: Counter[str] = Counter()
        selected_code_counts: Counter[str] = Counter()
        selected_groups: dict[str, set[str]] = defaultdict(set)
        multiple_code_encounters = 0
        multiple_seq1_encounters = 0
        missing_seq1_encounters = 0
        identity_mismatch_count = 0

        for enc, code_rows in diagnoses_by_encounter.items():
            feature = feature_by_encounter.get(enc)
            if feature is None:
                exclusion_reasons["no_matching_encounter_feature_row"] += 1
                continue
            if len(code_rows) > 1:
                multiple_code_encounters += 1
            # The source importer stores sequence number as text. Require exactly one 1.
            first_listed = [
                r for r in code_rows
                if (r.get("source_diagnosis_sequence_number") or "").strip() == "1"
            ]
            if len(first_listed) == 0:
                missing_seq1_encounters += 1
                exclusion_reasons["no_seq_num_1_code"] += 1
                continue
            if len(first_listed) != 1:
                multiple_seq1_encounters += 1
                exclusion_reasons["multiple_seq_num_1_codes"] += 1
                continue

            label = first_listed[0]
            sample_id = (feature.get("sample_id") or "").strip()
            patient_id = (feature.get("patient_group_id") or "").strip()
            if sample_id != (label.get("sample_id") or "").strip() or patient_id != (label.get("patient_group_id") or "").strip():
                identity_mismatch_count += 1
                exclusion_reasons["sample_or_patient_group_mismatch"] += 1
                continue

            code_system = (label.get("source_diagnosis_code_system") or "").strip().upper()
            code = (label.get("source_diagnosis_code") or "").strip()
            display = (label.get("source_diagnosis_display") or "").strip()
            if code_system not in {"ICD-9-CM", "ICD-10-CM"} or not code:
                exclusion_reasons["invalid_or_missing_code_system_or_code"] += 1
                continue
            # A namespaced code identity is intentionally NOT an ICD crosswalk or disease ontology mapping.
            code_id_prefix = "ICD9CM" if code_system == "ICD-9-CM" else "ICD10CM"
            target_code_id = f"{code_id_prefix}:{code}"
            selected_code_counts[target_code_id] += 1
            selected_groups[target_code_id].add(patient_id)

            out: dict[str, str] = {
                "sample_id": sample_id,
                "patient_group_id": patient_id,
                "dataset_source": feature.get("dataset_source", "MIMIC-IV-ED Demo"),
                "dataset_version": feature.get("dataset_version", "2.2"),
                "source_encounter_id": enc,
                "index_time": feature.get("index_time", ""),
                "chief_complaint_text": (feature.get("chief_complaint_text") or "").strip(),
                "target_code_id": target_code_id,
                "target_code_system": code_system,
                "target_code": code,
                "target_display": display or target_code_id,
                "label_source": "coded_discharge_proxy",
                "label_status": "proxy_only_not_clinician_confirmed",
                "target_selection_method": "first_listed_seq_num_1_administrative_code_proxy_not_clinical_primary",
            }
            for col in NUMERIC_FEATURES:
                out[col] = finite_numeric(feature.get(col))
            # temperature_source_value is deliberately not copied into model features.
            pilot_rows.append(out)

        if not pilot_rows:
            raise ValueError("No encounters qualified for the first-listed coded-discharge proxy pilot dataset.")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        if OUTPUT_DATASET.exists() and not args.force:
            raise FileExistsError(f"Pilot dataset already exists; use --force to back up and replace: {OUTPUT_DATASET}")
        if OUTPUT_DATASET.exists() and args.force:
            from shutil import copy2
            backup = OUTPUT_DATASET.with_name(OUTPUT_DATASET.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
            copy2(OUTPUT_DATASET, backup)
            print(f"BACKUP: {backup}")

        write_csv(OUTPUT_DATASET, pilot_rows)
        audit = {
            "created_at_utc": utc_now(),
            "status": "limited_scope_research_pilot_not_full_clinical_phase2_signoff",
            "source_dataset": "MIMIC-IV-ED Demo",
            "source_version": import_audit.get("dataset_version", "2.2"),
            "source_citation": "Johnson et al. (2023), MIMIC-IV-ED Demo v2.2, PhysioNet, DOI: 10.13026/jzz5-vs76",
            "license_note": "MIMIC-IV-ED Demo is distributed under ODbL-1.0; retain attribution and comply with the license.",
            "input_staging_rows": {"encounter_features": len(features), "diagnosis_rows": len(diagnoses)},
            "output_rows": len(pilot_rows),
            "distinct_patients": len({r["patient_group_id"] for r in pilot_rows}),
            "distinct_first_listed_code_labels": len(selected_code_counts),
            "multiple_code_encounters": multiple_code_encounters,
            "missing_seq_num_1_encounters": missing_seq1_encounters,
            "multiple_seq_num_1_encounters": multiple_seq1_encounters,
            "identity_mismatches_excluded": identity_mismatch_count,
            "exclusion_reasons": dict(exclusion_reasons),
            "code_label_support": [
                {"target_code_id": key, "encounters": selected_code_counts[key], "distinct_patient_groups": len(selected_groups[key])}
                for key in sorted(selected_code_counts, key=lambda k: (-len(selected_groups[k]), -selected_code_counts[k], k))
            ],
            "input_features": NUMERIC_FEATURES + ["chief_complaint_text"],
            "excluded_features": {
                "temperature": "Excluded from this pilot because the source warns some rows may use the wrong unit and row-level units are not resolved.",
                "126_inherited_symptom_features": "Not present as structured MIMIC-IV-ED triage fields; not inferred from complaint text.",
                "complaint_to_symptom_binary_mapping": "Not used in this text-vector pilot. Raw deidentified complaint text is retained as a text feature; no binary symptom is inferred.",
                "age_and_recorded_sex": "Excluded pending separate fairness review.",
                "medical_history_codes": "Excluded pending separate coding/privacy and temporal review.",
                "triage_acuity_and_disposition": "Never used as disease-model inputs.",
            },
            "multiple_diagnosis_policy": "One first-listed seq_num=1 administrative discharge-code proxy per encounter; not asserted to be a clinically adjudicated primary diagnosis. All non-selected codes remain in the original long-format staging file.",
            "code_identity_policy": "target_code_id is a source-system-qualified code identity. No ICD-9/ICD-10 crosswalk, synonym merge, or canonical clinical disease mapping is claimed.",
            "label_provenance": "All targets are coded_discharge_proxy and must be evaluated/reported separately from clinician-confirmed outcomes.",
            "temperature_conversion": "None. The raw source temperature is not used in this pilot dataset.",
            "production_model_modified": False,
            "clinical_validation_complete": False,
            "approved_for_clinical_use": False,
        }
        OUTPUT_AUDIT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        print("LIMITED-SCOPE PHASE 2 PILOT DATASET CREATED")
        print(f"Rows: {len(pilot_rows)}")
        print(f"Distinct patient groups: {audit['distinct_patients']}")
        print(f"Distinct source-coded targets: {len(selected_code_counts)}")
        print(f"Multiple-diagnosis encounters: {multiple_code_encounters}")
        print(f"Dataset: {OUTPUT_DATASET}")
        print(f"Audit: {OUTPUT_AUDIT}")
        print("Important: this is NOT completion of all original clinical review sheets or clinical validation.")
        return 0
    except Exception as exc:
        print(f"PHASE 2 PILOT BUILD FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
