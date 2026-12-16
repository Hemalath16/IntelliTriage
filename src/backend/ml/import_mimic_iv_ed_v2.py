#!/usr/bin/env python3
"""Stage credentialed MIMIC-IV-ED data for IntelliTriage Multimodal V2.

This importer creates research staging files only. It does NOT:
- download or bypass access controls for MIMIC data;
- infer structured symptoms from chief-complaint text;
- convert MIMIC triage temperature automatically (the source documentation warns
  that Fahrenheit values may be mixed with incorrectly documented Celsius values);
- map ICD diagnoses to canonical IntelliTriage disease labels;
- mark any diagnosis as approved training ground truth;
- create or modify a model or the production API.

Run from any directory. See --help for required arguments.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import pandas as pd
except ImportError as exc:  # pragma: no cover - environment-specific
    raise SystemExit(
        "pandas is required. Activate the backend .venv and run: python -m pip install pandas"
    ) from exc

SCRIPT_PATH = Path(__file__).resolve()
BACKEND_ROOT = SCRIPT_PATH.parents[1]
ML_ROOT = BACKEND_ROOT / "ml"
V2_SCHEMA = ML_ROOT / "schemas" / "multimodal_v2_feature_schema.json"

ED_REQUIRED = {
    "edstays": ["subject_id", "stay_id", "intime", "gender"],
    "triage": [
        "subject_id", "stay_id", "temperature", "heartrate", "resprate", "o2sat",
        "sbp", "dbp", "pain", "acuity", "chiefcomplaint",
    ],
    "diagnosis": ["subject_id", "stay_id", "seq_num", "icd_code", "icd_version", "icd_title"],
}

FEATURE_STAGE_COLUMNS = [
    "sample_id", "patient_group_id", "dataset_source", "dataset_version",
    "source_encounter_id", "index_time", "age_years", "recorded_sex",
    "chief_complaint_text", "temperature_c", "temperature_source_value",
    "temperature_unit_status", "heart_rate_bpm", "respiratory_rate_per_min",
    "oxygen_saturation_percent", "systolic_bp_mmhg", "diastolic_bp_mmhg",
    "pain_score_0_10", "medical_history_codes_json", "medical_history_as_of_time",
    "medical_history_source", "triage_record_present", "symptom_mapping_status",
]

DIAGNOSIS_STAGE_COLUMNS = [
    "sample_id", "patient_group_id", "dataset_source", "dataset_version",
    "source_encounter_id", "source_diagnosis_code", "source_diagnosis_code_system",
    "source_diagnosis_display", "source_diagnosis_sequence_number",
    "sequence_number_is_1_flag", "label_source", "label_status",
    "canonical_disease_id", "canonical_disease_name", "mapping_review_note",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def find_table(directory: Path, table: str) -> Path:
    if not directory.exists() or not directory.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {directory}")
    candidates = {f"{table}.csv", f"{table}.csv.gz"}
    for item in directory.iterdir():
        if item.is_file() and item.name.lower() in candidates:
            return item
    raise FileNotFoundError(
        f"Could not find {table}.csv or {table}.csv.gz in {directory}"
    )


def read_table(path: Path, required: list[str], optional: list[str] | None = None) -> pd.DataFrame:
    header = pd.read_csv(path, nrows=0, compression="infer")
    available = list(header.columns)
    missing = [col for col in required if col not in available]
    if missing:
        raise ValueError(f"{path.name} is missing required columns: {missing}")
    selected = required + [col for col in (optional or []) if col in available and col not in required]
    dtype_map = {
        "subject_id": "string", "stay_id": "string", "hadm_id": "string",
        "gender": "string", "icd_code": "string", "icd_version": "string",
    }
    return pd.read_csv(
        path,
        usecols=selected,
        dtype={key: value for key, value in dtype_map.items() if key in selected},
        low_memory=False,
        compression="infer",
    )


def numeric_series(frame: pd.DataFrame, source: str) -> pd.Series:
    return pd.to_numeric(frame[source], errors="coerce")


def make_age_lookup(hosp_dir: Path | None) -> tuple[dict[str, float], dict[str, Any]]:
    audit: dict[str, Any] = {"age_source_available": False, "age_method": None, "age_rows_used": 0}
    if hosp_dir is None:
        return {}, audit
    patients_path = None
    try:
        patients_path = find_table(hosp_dir, "patients")
    except FileNotFoundError:
        return {}, audit

    patients = read_table(patients_path, ["subject_id", "anchor_age", "anchor_year"])
    patients["anchor_age"] = pd.to_numeric(patients["anchor_age"], errors="coerce")
    patients["anchor_year"] = pd.to_numeric(patients["anchor_year"], errors="coerce")
    patients = patients.dropna(subset=["subject_id", "anchor_age", "anchor_year"])
    patients = patients.drop_duplicates(subset=["subject_id"], keep=False)
    # Store the age anchor; the encounter year is applied later using the deidentified timeline.
    lookup = {
        str(row.subject_id): (float(row.anchor_age), int(row.anchor_year))
        for row in patients.itertuples(index=False)
    }
    audit.update({
        "age_source_available": True,
        "age_source_file": str(patients_path),
        "age_method": "anchor_age + (year(edstays.intime) - anchor_year), with MIMIC-IV ages over 89 top-coded to 91; approximate source-derived age",
        "age_rows_used": len(lookup),
    })
    return lookup, audit


def make_history_lookup(hosp_dir: Path | None) -> tuple[dict[str, list[tuple[int, str, str]]], dict[str, Any]]:
    audit: dict[str, Any] = {
        "prior_history_enabled": False,
        "prior_history_source_available": False,
        "prior_history_code_rows_loaded": 0,
    }
    if hosp_dir is None:
        return {}, audit

    try:
        admissions_path = find_table(hosp_dir, "admissions")
        diagnoses_path = find_table(hosp_dir, "diagnoses_icd")
    except FileNotFoundError:
        return {}, audit

    admissions = read_table(admissions_path, ["subject_id", "hadm_id", "dischtime"])
    diagnoses = read_table(diagnoses_path, ["subject_id", "hadm_id", "icd_code", "icd_version"])
    admissions["dischtime"] = pd.to_datetime(admissions["dischtime"], errors="coerce")
    admissions = admissions.dropna(subset=["subject_id", "hadm_id", "dischtime"])
    diagnoses = diagnoses.dropna(subset=["subject_id", "hadm_id", "icd_code", "icd_version"])

    joined = diagnoses.merge(
        admissions[["subject_id", "hadm_id", "dischtime"]],
        on=["subject_id", "hadm_id"], how="inner", validate="many_to_one",
    )
    joined["icd_version"] = joined["icd_version"].astype(str)
    grouped: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    for row in joined.itertuples(index=False):
        version = str(row.icd_version).strip()
        if version in {"9", "9.0"}:
            code_system = "ICD-9-CM"
        elif version in {"10", "10.0"}:
            code_system = "ICD-10-CM"
        else:
            code_system = f"ICD-version-{version}"
        grouped[str(row.subject_id)].append((int(row.dischtime.value), code_system, str(row.icd_code).strip()))

    for subject_id in grouped:
        grouped[subject_id].sort(key=lambda item: item[0])

    audit.update({
        "prior_history_enabled": True,
        "prior_history_source_available": True,
        "prior_history_admissions_file": str(admissions_path),
        "prior_history_diagnoses_file": str(diagnoses_path),
        "prior_history_code_rows_loaded": int(len(joined)),
        "prior_history_temporal_rule": "Only prior hospital diagnosis codes with dischtime strictly before ED index_time are included.",
        "prior_history_limitation": "Coded prior inpatient diagnoses are proxies for medical history, not a complete problem list or clinician-reconciled history.",
    })
    return grouped, audit


def serialize_prior_history(
    history_lookup: dict[str, list[tuple[int, str, str]]], subject_id: str, index_time: pd.Timestamp
) -> tuple[str, str, str]:
    events = history_lookup.get(subject_id, [])
    if not events or pd.isna(index_time):
        return "", "", ""
    cut = bisect.bisect_left([item[0] for item in events], int(index_time.value))
    unique: dict[tuple[str, str], None] = {}
    for _, code_system, code in events[:cut]:
        if code_system and code:
            unique[(code_system, code)] = None
    if not unique:
        return "", "", ""
    payload = [{"code_system": system, "code": code} for system, code in sorted(unique)]
    return (
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        index_time.isoformat(),
        "MIMIC-IV prior inpatient discharge diagnosis codes; coded-history proxy; clinical review required",
    )


def backup_existing(paths: list[Path], force: bool) -> None:
    existing = [path for path in paths if path.exists()]
    if existing and not force:
        listing = "\n".join(f" - {path}" for path in existing)
        raise FileExistsError(
            "Staging output already exists. Nothing was overwritten. Use --force to back up and replace:\n" + listing
        )
    if existing and force:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        for path in existing:
            backup = path.with_name(path.name + f".backup-{stamp}")
            shutil.copy2(path, backup)
            print(f"BACKUP: {backup}")


def code_system_from_version(value: Any) -> str:
    text = str(value).strip()
    if text in {"9", "9.0"}:
        return "ICD-9-CM"
    if text in {"10", "10.0"}:
        return "ICD-10-CM"
    return f"ICD-version-{text}" if text else "unknown"


def import_dataset(args: argparse.Namespace) -> int:
    ed_dir = args.ed_dir.resolve()
    output_dir = args.output_dir.resolve()
    schema_path = V2_SCHEMA
    if not schema_path.exists():
        raise FileNotFoundError(
            f"V2 schema not found: {schema_path}. Run ml/prepare_multimodal_v2.py first."
        )
    with schema_path.open("r", encoding="utf-8") as handle:
        schema = json.load(handle)
    if schema.get("schema_id") != "intellitriage_multimodal_v2":
        raise ValueError("Unexpected V2 schema_id; refusing to stage data against an unknown schema.")

    edstays_path = find_table(ed_dir, "edstays")
    triage_path = find_table(ed_dir, "triage")
    diagnosis_path = find_table(ed_dir, "diagnosis")

    edstays = read_table(edstays_path, ED_REQUIRED["edstays"])
    triage = read_table(triage_path, ED_REQUIRED["triage"])
    diagnosis = read_table(diagnosis_path, ED_REQUIRED["diagnosis"])

    # Enforce one row per ED stay and one triage row per stay. Never silently choose a record.
    if edstays["stay_id"].duplicated().any():
        examples = edstays.loc[edstays["stay_id"].duplicated(keep=False), "stay_id"].head(10).tolist()
        raise ValueError(f"edstays.csv contains duplicate stay_id values, e.g. {examples}")
    if triage["stay_id"].duplicated().any():
        examples = triage.loc[triage["stay_id"].duplicated(keep=False), "stay_id"].head(10).tolist()
        raise ValueError(
            f"triage.csv contains multiple rows for a stay, e.g. {examples}. Resolve duplicates explicitly before import."
        )

    edstays["intime"] = pd.to_datetime(edstays["intime"], errors="coerce")
    if edstays["intime"].isna().any():
        bad = int(edstays["intime"].isna().sum())
        raise ValueError(f"edstays.csv contains {bad} missing/unparseable intime values; index_time cannot be set safely.")

    input_stay_count = int(len(edstays))
    if args.max_stays is not None:
        if args.max_stays < 1:
            raise ValueError("--max-stays must be a positive integer")
        edstays = edstays.head(args.max_stays).copy()

    # Join triage by stay_id, then verify patient grouping keys agree.
    stay_keys = edstays[["subject_id", "stay_id", "intime", "gender"]].copy()
    triage_cols = [
        "subject_id", "stay_id", "temperature", "heartrate", "resprate", "o2sat",
        "sbp", "dbp", "pain", "acuity", "chiefcomplaint",
    ]
    merged = stay_keys.merge(
        triage[triage_cols], on="stay_id", how="left", suffixes=("_stay", "_triage"),
        validate="one_to_one", indicator=True,
    )
    triage_subject_mismatch = (
        merged["_merge"].eq("both") & (merged["subject_id_stay"].astype(str) != merged["subject_id_triage"].astype(str))
    )
    mismatch_count = int(triage_subject_mismatch.sum())
    if mismatch_count:
        raise ValueError(
            f"Found {mismatch_count} triage rows whose subject_id does not match edstays for the same stay_id."
        )
    triage_present = merged["_merge"].eq("both")

    # Optional MIMIC-IV/hosp enrichment. No hospital data are downloaded by this script.
    hosp_dir = args.hosp_dir.resolve() if args.hosp_dir else None
    age_lookup, age_audit = make_age_lookup(hosp_dir)
    history_lookup: dict[str, list[tuple[int, str, str]]] = {}
    history_audit: dict[str, Any] = {"prior_history_enabled": False, "prior_history_source_available": False}
    if args.include_prior_history:
        if hosp_dir is None:
            raise ValueError("--include-prior-history requires --hosp-dir pointing to the MIMIC-IV hosp folder.")
        history_lookup, history_audit = make_history_lookup(hosp_dir)
        if not history_audit.get("prior_history_source_available"):
            raise FileNotFoundError(
                "Prior history requested, but admissions.csv and/or diagnoses_icd.csv were not found in --hosp-dir."
            )

    # Keep only diagnosis records attached to imported ED stays and verify patient IDs.
    selected_stay_ids = set(edstays["stay_id"].astype(str))
    diagnosis_for_subset = diagnosis[diagnosis["stay_id"].astype(str).isin(selected_stay_ids)].copy()
    diagnosis_orphan_count = int(len(diagnosis) - len(diagnosis_for_subset))
    stay_subject = stay_keys[["stay_id", "subject_id"]].drop_duplicates("stay_id")
    diagnosis_for_subset = diagnosis_for_subset.merge(
        stay_subject, on="stay_id", how="left", suffixes=("_diagnosis", "_stay"), validate="many_to_one"
    )
    diagnosis_mismatch = diagnosis_for_subset["subject_id_diagnosis"].astype(str) != diagnosis_for_subset["subject_id_stay"].astype(str)
    diagnosis_subject_mismatch_count = int(diagnosis_mismatch.sum())
    diagnosis_for_subset = diagnosis_for_subset.loc[~diagnosis_mismatch].copy()

    # Create a lean encounter staging file. Symptom binary columns are intentionally NOT inferred
    # from free-text chief complaints; their status remains an explicit follow-up mapping task.
    records: list[dict[str, Any]] = []
    temperature_review_count = 0
    pain_parse_failure_count = 0
    age_derived_count = 0
    history_rows_count = 0

    merged = merged.drop(columns=["_merge"])
    for row in merged.itertuples(index=False):
        subject_id = str(getattr(row, "subject_id_stay"))
        stay_id = str(getattr(row, "stay_id"))
        index_time = getattr(row, "intime")
        raw_temp = getattr(row, "temperature")
        temp_text = "" if pd.isna(raw_temp) else str(raw_temp).strip()
        if temp_text:
            temperature_review_count += 1
        # Do not normalize temp because the official table documentation warns that some
        # values may be in Celsius despite the field generally being Fahrenheit.
        raw_age_anchor = age_lookup.get(subject_id)
        age_years: Any = ""
        if raw_age_anchor is not None:
            anchor_age, anchor_year = raw_age_anchor
            # MIMIC-IV top-codes patients older than 89 to anchor_age=91.
            # Do not add elapsed years to that top-coded value.
            if anchor_age > 89:
                candidate_age = 91.0
            else:
                candidate_age = anchor_age + (int(index_time.year) - anchor_year)
                if candidate_age > 89:
                    candidate_age = 91.0
            if math.isfinite(candidate_age) and 0 <= candidate_age <= 91:
                age_years = round(candidate_age, 2)
                age_derived_count += 1

        pain_raw = getattr(row, "pain")
        pain_numeric = pd.to_numeric(pd.Series([pain_raw]), errors="coerce").iloc[0]
        pain_score: Any = ""
        if pd.notna(pain_numeric) and 0 <= float(pain_numeric) <= 10:
            pain_score = float(pain_numeric)
        elif not pd.isna(pain_raw) and str(pain_raw).strip():
            pain_parse_failure_count += 1

        history_json, history_as_of, history_source = serialize_prior_history(history_lookup, subject_id, index_time)
        if history_json:
            history_rows_count += 1

        records.append({
            "sample_id": f"mimic_iv_ed_{stay_id}",
            "patient_group_id": f"mimic_iv_subject_{subject_id}",
            "dataset_source": "MIMIC-IV-ED",
            "dataset_version": args.ed_version,
            "source_encounter_id": stay_id,
            "index_time": index_time.isoformat(),
            "age_years": age_years,
            "recorded_sex": "" if pd.isna(getattr(row, "gender")) else str(getattr(row, "gender")).strip(),
            "chief_complaint_text": "" if pd.isna(getattr(row, "chiefcomplaint")) else str(getattr(row, "chiefcomplaint")).strip(),
            "temperature_c": "",
            "temperature_source_value": temp_text,
            "temperature_unit_status": "needs_unit_review_mixed_fahrenheit_celsius" if temp_text else "missing",
            "heart_rate_bpm": numeric_or_blank(getattr(row, "heartrate")),
            "respiratory_rate_per_min": numeric_or_blank(getattr(row, "resprate")),
            "oxygen_saturation_percent": numeric_or_blank(getattr(row, "o2sat")),
            "systolic_bp_mmhg": numeric_or_blank(getattr(row, "sbp")),
            "diastolic_bp_mmhg": numeric_or_blank(getattr(row, "dbp")),
            "pain_score_0_10": pain_score,
            "medical_history_codes_json": history_json,
            "medical_history_as_of_time": history_as_of,
            "medical_history_source": history_source,
            "triage_record_present": bool(getattr(row, "_merge")) if hasattr(row, "_merge") else bool(triage_present.iloc[len(records)-1]),
            "symptom_mapping_status": "not_mapped_chief_complaint_requires_reviewed_phrase_mapping",
        })

    feature_frame = pd.DataFrame.from_records(records, columns=FEATURE_STAGE_COLUMNS)

    # Preserve each diagnosis row independently. None is promoted to a canonical training label.
    diagnosis_records: list[dict[str, Any]] = []
    for row in diagnosis_for_subset.itertuples(index=False):
        subject_id = str(row.subject_id_stay)
        stay_id = str(row.stay_id)
        code = "" if pd.isna(row.icd_code) else str(row.icd_code).strip()
        version = "" if pd.isna(row.icd_version) else str(row.icd_version).strip()
        title = "" if pd.isna(row.icd_title) else str(row.icd_title).strip()
        seq = "" if pd.isna(row.seq_num) else str(row.seq_num)
        diagnosis_records.append({
            "sample_id": f"mimic_iv_ed_{stay_id}",
            "patient_group_id": f"mimic_iv_subject_{subject_id}",
            "dataset_source": "MIMIC-IV-ED",
            "dataset_version": args.ed_version,
            "source_encounter_id": stay_id,
            "source_diagnosis_code": code,
            "source_diagnosis_code_system": code_system_from_version(version),
            "source_diagnosis_display": title,
            "source_diagnosis_sequence_number": seq,
            "sequence_number_is_1_flag": str(seq) == "1",
            "label_source": "coded_discharge_proxy",
            "label_status": "needs_review",
            "canonical_disease_id": "",
            "canonical_disease_name": "",
            "mapping_review_note": "Billed discharge diagnosis coded after ED discharge. Map and clinically review; do not assume seq_num=1 is a definitive primary diagnosis.",
        })
    diagnosis_frame = pd.DataFrame.from_records(diagnosis_records, columns=DIAGNOSIS_STAGE_COLUMNS)

    output_dir.mkdir(parents=True, exist_ok=True)
    feature_path = output_dir / "mimic_iv_ed_v2_encounter_features_staging.csv"
    diagnosis_path = output_dir / "mimic_iv_ed_v2_diagnosis_labels_staging.csv"
    audit_path = output_dir / "mimic_iv_ed_v2_import_audit.json"
    backup_existing([feature_path, diagnosis_path, audit_path], args.force)

    feature_frame.to_csv(feature_path, index=False, encoding="utf-8-sig", na_rep="")
    diagnosis_frame.to_csv(diagnosis_path, index=False, encoding="utf-8-sig", na_rep="")

    audit = {
        "created_at_utc": utc_now(),
        "dataset": "MIMIC-IV-ED",
        "dataset_version": args.ed_version,
        "source_files": {
            "edstays": str(edstays_path), "triage": str(triage_path), "diagnosis": str(diagnosis_path),
            "hosp_directory": str(hosp_dir) if hosp_dir else None,
        },
        "output_files": {
            "encounter_features_staging": str(feature_path),
            "diagnosis_labels_staging": str(diagnosis_path),
        },
        "counts": {
            "edstays_in_source": input_stay_count,
            "edstays_imported": int(len(feature_frame)),
            "triage_rows_in_source": int(len(triage)),
            "stays_with_triage": int(feature_frame["triage_record_present"].sum()),
            "stays_without_triage": int((~feature_frame["triage_record_present"].astype(bool)).sum()),
            "diagnosis_rows_in_source": int(len(diagnosis)),
            "diagnosis_rows_imported": int(len(diagnosis_frame)),
            "diagnosis_rows_without_matching_imported_stay": diagnosis_orphan_count,
            "diagnosis_subject_id_mismatches_excluded": diagnosis_subject_mismatch_count,
            "stays_with_at_least_one_diagnosis": int(diagnosis_frame["source_encounter_id"].nunique()) if not diagnosis_frame.empty else 0,
            "temperature_values_needing_unit_review": temperature_review_count,
            "pain_values_not_parsed_as_0_to_10": pain_parse_failure_count,
            "age_values_derived": age_derived_count,
            "encounters_with_prior_history_codes": history_rows_count,
        },
        "field_coverage": {
            column: int(feature_frame[column].replace("", pd.NA).notna().sum())
            for column in [
                "age_years", "recorded_sex", "chief_complaint_text", "temperature_source_value",
                "heart_rate_bpm", "respiratory_rate_per_min", "oxygen_saturation_percent",
                "systolic_bp_mmhg", "diastolic_bp_mmhg", "pain_score_0_10", "medical_history_codes_json",
            ]
        },
        "source_limitations": [
            "Triage table has no observation timestamp; edstays.intime is used as an approximate index_time.",
            "Triage temperature is generally Fahrenheit, but the official documentation warns some values may be incorrectly recorded as Celsius. Raw values are preserved and temperature_c is intentionally left blank for review.",
            "Chief complaint is free text; no binary symptoms are inferred. The 126 inherited symptom columns remain unmapped until a phrase mapping is clinically reviewed.",
            "Discharge diagnosis codes are assigned after ED discharge for billing. All are coded_discharge_proxy and needs_review; no canonical disease mapping or training approval is performed.",
            "Triage acuity and discharge disposition are excluded from disease-model inputs to prevent target leakage and keep urgency separate.",
            "MIMIC-IV-ED is from a US academic medical centre and does not replace validation using appropriately approved local Indian clinical data.",
        ],
        "optional_enrichment": {**age_audit, **history_audit},
        "training_ready": False,
        "training_ready_reason": [
            "Symptom phrase mapping has not been clinically reviewed.",
            "Temperature units require source-level review before conversion to degrees Celsius.",
            "Diagnosis codes have not been mapped to canonical disease labels or clinically adjudicated.",
            "Coded discharge proxy labels must be evaluated separately from clinician-confirmed labels.",
            "The staging outputs are not the final V2 training CSV.",
        ],
        "partial_import": args.max_stays is not None,
        "restricted_data_warning": "Keep MIMIC-derived files inside an access-controlled local research workspace. Do not commit raw or derived restricted data to GitHub or share it outside the dataset Data Use Agreement.",
    }
    with audit_path.open("w", encoding="utf-8") as handle:
        json.dump(audit, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    print("\nMIMIC-IV-ED staging import completed.")
    print(f"Encounter feature rows: {len(feature_frame):,}")
    print(f"Diagnosis code rows: {len(diagnosis_frame):,}")
    print(f"Stays with triage: {int(feature_frame['triage_record_present'].sum()):,}")
    print(f"Temperature values requiring unit review: {temperature_review_count:,}")
    print(f"Rows with imported prior history codes: {history_rows_count:,}")
    print(f"\nCreated: {feature_path}")
    print(f"Created: {diagnosis_path}")
    print(f"Created: {audit_path}")
    print("TRAINING READY: NO (by design; mapping and review are required).")
    return 0


def numeric_or_blank(value: Any) -> Any:
    if pd.isna(value):
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return number if math.isfinite(number) else ""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create research staging CSVs from locally downloaded, access-approved MIMIC-IV-ED data."
    )
    parser.add_argument("--ed-dir", type=Path, required=True,
                        help="Directory containing MIMIC-IV-ED edstays.csv, triage.csv, and diagnosis.csv (or .csv.gz).")
    parser.add_argument("--hosp-dir", type=Path,
                        help="Optional MIMIC-IV hosp directory containing patients.csv; may also contain admissions.csv and diagnoses_icd.csv.")
    parser.add_argument("--include-prior-history", action="store_true",
                        help="Include only prior inpatient diagnosis codes whose discharge time is before ED index_time. Requires --hosp-dir with admissions.csv and diagnoses_icd.csv.")
    parser.add_argument("--ed-version", default="2.2", help="MIMIC-IV-ED version string (default: 2.2).")
    parser.add_argument("--output-dir", type=Path,
                        default=ML_ROOT / "data" / "multimodal_v2" / "import_staging",
                        help="Output directory (default: ml/data/multimodal_v2/import_staging).")
    parser.add_argument("--max-stays", type=int,
                        help="Optional small import limit for a technical check only. Such output is marked partial and is not for training.")
    parser.add_argument("--force", action="store_true",
                        help="Back up existing staging outputs before replacing them.")
    args = parser.parse_args()
    try:
        return import_dataset(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
