#!/usr/bin/env python3
"""Build and finalize the IntelliTriage Multimodal V2 Phase 2 review pack (review-exclusion support).

This script does not invent clinical mappings, temperature units, or diagnosis labels.
It creates human-review CSVs from the existing MIMIC-IV-ED staging files. After the
review files have been completed and signed off, --finalize builds one row per
encounter and calls prepare_multimodal_v2.py --validate on the output.

Multiple diagnosis policy: exactly one explicitly reviewed primary target per
included encounter; all other codes remain secondary in the source long table.
seq_num=1 is recorded as evidence for review only and is never auto-selected.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ML_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = ML_ROOT.parent
DATA_ROOT = ML_ROOT / "data" / "multimodal_v2"
STAGING = DATA_ROOT / "import_staging"
REVIEW = DATA_ROOT / "phase2_review"
FEATURES_PATH = STAGING / "mimic_iv_ed_v2_encounter_features_staging.csv"
DIAGNOSES_PATH = STAGING / "mimic_iv_ed_v2_diagnosis_labels_staging.csv"
AUDIT_PATH = STAGING / "mimic_iv_ed_v2_import_audit.json"
SCHEMA_PATH = ML_ROOT / "schemas" / "multimodal_v2_feature_schema.json"
LEGACY_SCHEMA_PATH = ML_ROOT / "disease_feature_schema.json"
TEMPLATE_PATH = DATA_ROOT / "multimodal_v2_training_template.csv"
PREPARE_SCRIPT = ML_ROOT / "prepare_multimodal_v2.py"

TEMP_REVIEW = REVIEW / "temperature_unit_review.csv"
COMPLAINT_REVIEW = REVIEW / "chief_complaint_symptom_review.csv"
FEATURE_REVIEW = REVIEW / "inherited_symptom_feature_review.csv"
CODE_REVIEW = REVIEW / "icd_disease_code_mapping_review.csv"
ROLE_REVIEW = REVIEW / "diagnosis_encounter_target_review.csv"
PACK_AUDIT = REVIEW / "phase2_review_pack_audit.json"
PROTOCOL = ML_ROOT / "docs" / "MULTIMODAL_V2_PHASE2_REVIEW_PROTOCOL.md"
FINAL_DATASET = DATA_ROOT / "multimodal_v2_training.csv"
FINAL_AUDIT = DATA_ROOT / "multimodal_v2_training_audit.json"


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def norm_phrase(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).casefold()


def parse_json_array(value: str, field: str, row_num: int) -> list[Any]:
    try:
        result = json.loads(value or "[]")
    except json.JSONDecodeError as exc:
        raise ValueError(f"{field}, row {row_num}: invalid JSON: {exc}") from exc
    if not isinstance(result, list):
        raise ValueError(f"{field}, row {row_num}: expected a JSON array")
    return result


def get_symptom_features() -> list[dict[str, str]]:
    legacy = json.loads(LEGACY_SCHEMA_PATH.read_text(encoding="utf-8"))
    items = [
        item for item in legacy.get("input_features", [])
        if item.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    if len(items) != 126:
        raise ValueError(f"Expected 126 inherited symptom features; found {len(items)}")
    names = [x.get("dataset_column", "") for x in items]
    if not all(names) or len(names) != len(set(names)):
        raise ValueError("Legacy symptom feature names are missing or duplicated")
    return items


def correct_demo_source_metadata(audit: dict[str, Any]) -> dict[str, Any]:
    """Correct stale full-dataset credentialing language for the committed Demo 2.2 source."""
    source_text = json.dumps({
        "source_files": audit.get("source_files", {}),
        "source_directory_name": audit.get("source_directory_name", ""),
        "source_variant": audit.get("source_variant", ""),
    }, ensure_ascii=False).casefold()
    is_demo = "demo" in source_text
    if not is_demo:
        return {"source_variant": "not_confirmed_as_demo", "license": "not_assumed"}

    mapping_path = ML_ROOT / "sources" / "mimic_iv_ed_source_mapping.json"
    if mapping_path.exists():
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        mapping["dataset"] = "MIMIC-IV-ED Demo"
        mapping["official_page"] = "https://physionet.org/content/mimic-iv-ed-demo/2.2/"
        mapping["full_dataset_page"] = "https://physionet.org/content/mimic-iv-ed/2.2/"
        mapping["license"] = "Open Data Commons Open Database License v1.0 (ODbL-1.0)"
        mapping["access_note"] = (
            "This repository's current staging source path identifies MIMIC-IV-ED Demo 2.2. "
            "The Demo is openly accessible under ODbL-1.0; retain the required attribution and comply with the license. "
            "Do not confuse this 100-patient demo subset with the full MIMIC-IV-ED release, which requires "
            "credentialed PhysioNet access, human-subjects training, and a Data Use Agreement."
        )
        backup = mapping_path.with_name(mapping_path.name + ".phase2-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(mapping_path, backup)
        write_json(mapping_path, mapping)

    docs_path = ML_ROOT / "docs" / "MULTIMODAL_V2_DATA_PREPARATION.md"
    if docs_path.exists():
        docs = docs_path.read_text(encoding="utf-8")
        old = (
            "MIMIC access is credentialed and requires the applicable human-subjects training and signed Data Use Agreement. "
            "Every team member who accesses restricted data must have their own permitted access. Do not commit or share restricted raw data through GitHub."
        )
        new = (
            "The staging paths currently committed for this phase identify MIMIC-IV-ED Demo 2.2, an openly accessible "
            "100-patient subset distributed under the Open Data Commons Open Database License v1.0 (ODbL-1.0). "
            "Retain the dataset citation and comply with the license. This is distinct from the full MIMIC-IV-ED 2.2 "
            "release, which requires credentialed PhysioNet access, human-subjects training, and a signed Data Use Agreement. "
            "Never place full restricted data in this public repository."
        )
        if old in docs:
            backup = docs_path.with_name(docs_path.name + ".phase2-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
            shutil.copy2(docs_path, backup)
            docs_path.write_text(docs.replace(old, new), encoding="utf-8")

    audit_backup = AUDIT_PATH.with_name(AUDIT_PATH.name + ".phase2-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    if AUDIT_PATH.exists():
        shutil.copy2(AUDIT_PATH, audit_backup)
    audit["source_variant"] = "MIMIC-IV-ED Demo 2.2"
    audit["source_license"] = "Open Data Commons Open Database License v1.0 (ODbL-1.0)"
    audit["source_access_note"] = (
        "Demo subset: publicly accessible under ODbL-1.0. Full MIMIC-IV-ED release is separate and credentialed."
    )
    audit["restricted_data_warning"] = (
        "Current staging inputs are from the openly accessible MIMIC-IV-ED Demo 2.2. "
        "Retain ODbL-1.0 attribution and license notices. Do not mix or commit full restricted MIMIC-IV-ED files."
    )
    write_json(AUDIT_PATH, audit)
    return {"source_variant": "MIMIC-IV-ED Demo 2.2", "license": "ODbL-1.0"}





def make_audit_paths_portable(audit: dict[str, Any]) -> None:
    """Avoid committing developer-specific absolute Windows paths in the import audit."""
    changed = False
    for section in ("source_files", "output_files"):
        values = audit.get(section)
        if not isinstance(values, dict):
            continue
        for key, value in list(values.items()):
            if isinstance(value, str) and value.strip():
                portable = re.split(r"[\\/]", value.strip())[-1]
                if portable != value:
                    values[key] = portable
                    changed = True
    if changed:
        if AUDIT_PATH.exists():
            backup = AUDIT_PATH.with_name(AUDIT_PATH.name + ".portable-path-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
            shutil.copy2(AUDIT_PATH, backup)
        write_json(AUDIT_PATH, audit)


def build_review_pack() -> int:
    feature_rows = read_csv(FEATURES_PATH)
    diagnosis_rows = read_csv(DIAGNOSES_PATH)
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8")) if AUDIT_PATH.exists() else {}
    source_access = correct_demo_source_metadata(audit)
    make_audit_paths_portable(audit)
    symptoms = get_symptom_features()
    REVIEW.mkdir(parents=True, exist_ok=True)

    # 1. Temperature review: raw value is retained; no unit or conversion is prefilled.
    temperature_rows = []
    for row in feature_rows:
        raw = (row.get("temperature_source_value") or "").strip()
        if not raw:
            continue
        temperature_rows.append({
            "sample_id": row.get("sample_id", ""),
            "source_encounter_id": row.get("source_encounter_id", ""),
            "index_time": row.get("index_time", ""),
            "source_temperature_value": raw,
            "official_documented_default_unit": "degrees Fahrenheit",
            "source_warning": "Some values may be incorrectly documented as Celsius; inspect source evidence row by row.",
            "approved_source_unit": "",
            "unit_evidence_reference": "",
            "review_status": "needs_review",
            "reviewed_by": "",
            "reviewed_at": "",
            "notes": "Do not infer unit from numeric magnitude alone. Preserve blank if the unit cannot be established.",
        })
    temp_cols = [
        "sample_id", "source_encounter_id", "index_time", "source_temperature_value",
        "official_documented_default_unit", "source_warning", "approved_source_unit",
        "unit_evidence_reference", "review_status", "reviewed_by", "reviewed_at", "notes",
    ]
    write_csv(TEMP_REVIEW, temp_cols, temperature_rows)

    # 2. Chief complaint phrase review: exact, normalized duplicates are grouped only for workload.
    phrase_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in feature_rows:
        phrase = (row.get("chief_complaint_text") or "").strip()
        if phrase:
            phrase_groups[norm_phrase(phrase)].append(row)
    complaint_rows = []
    for key, group in sorted(phrase_groups.items(), key=lambda x: x[0]):
        complaint_rows.append({
            "normalized_phrase_key": key,
            "source_phrase_example": group[0].get("chief_complaint_text", ""),
            "occurrence_count": len(group),
            "sample_ids_example": ";".join(x.get("sample_id", "") for x in group[:10]),
            "canonical_symptom_keys_json": "",
            "review_status": "needs_review",
            "mapping_rationale": "",
            "reviewed_by": "",
            "reviewed_at": "",
            "notes": "Use only clinically explicit symptoms. A diagnosis, procedure, transfer note, or vague phrase is not automatically a symptom.",
        })
    complaint_cols = [
        "normalized_phrase_key", "source_phrase_example", "occurrence_count", "sample_ids_example",
        "canonical_symptom_keys_json", "review_status", "mapping_rationale", "reviewed_by", "reviewed_at", "notes",
    ]
    write_csv(COMPLAINT_REVIEW, complaint_cols, complaint_rows)

    # 3. Review all 126 inherited features; do not treat inherited keys as approved definitions.
    feature_review_rows = []
    for item in symptoms:
        feature_review_rows.append({
            "legacy_dataset_column": item["dataset_column"],
            "inherited_normalized_key": item.get("normalized_input_key", ""),
            "reviewed_definition": "",
            "approved_canonical_symptom_key": "",
            "review_status": "needs_review",
            "clinical_review_basis": "",
            "reviewed_by": "",
            "reviewed_at": "",
            "notes": "Confirm the exact clinical meaning, granularity, and equivalence before approving this feature for cross-dataset use.",
        })
    feature_cols = [
        "legacy_dataset_column", "inherited_normalized_key", "reviewed_definition",
        "approved_canonical_symptom_key", "review_status", "clinical_review_basis", "reviewed_by", "reviewed_at", "notes",
    ]
    write_csv(FEATURE_REVIEW, feature_cols, feature_review_rows)

    # 4. ICD mapping is keyed by BOTH code system and code. Code strings are not converted to numbers.
    code_groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in diagnosis_rows:
        key = ((row.get("source_diagnosis_code_system") or "").strip(),
               (row.get("source_diagnosis_code") or "").strip())
        if all(key):
            code_groups[key].append(row)
    code_review_rows = []
    for (system, code), group in sorted(code_groups.items()):
        displays = sorted({(r.get("source_diagnosis_display") or "").strip() for r in group if (r.get("source_diagnosis_display") or "").strip()})
        code_review_rows.append({
            "source_code_system": system,
            "source_code": code,
            "source_display_variants": " | ".join(displays),
            "diagnosis_row_count": len(group),
            "encounter_count": len({r.get("source_encounter_id", "") for r in group}),
            "canonical_disease_id": "",
            "canonical_disease_name": "",
            "mapping_source_reference": "",
            "review_status": "needs_review",
            "reviewed_by": "",
            "reviewed_at": "",
            "notes": "Use the correct ICD-9-CM or ICD-10-CM release and an agreed canonical disease vocabulary. Do not fuzzy-map or merge code systems.",
        })
    code_cols = [
        "source_code_system", "source_code", "source_display_variants", "diagnosis_row_count", "encounter_count",
        "canonical_disease_id", "canonical_disease_name", "mapping_source_reference", "review_status", "reviewed_by", "reviewed_at", "notes",
    ]
    write_csv(CODE_REVIEW, code_cols, code_review_rows)

    # 5. Encounter-code role assignment; seq_num=1 is only shown as a review hint.
    role_groups: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in diagnosis_rows:
        key = (
            (row.get("source_encounter_id") or "").strip(),
            (row.get("source_diagnosis_code_system") or "").strip(),
            (row.get("source_diagnosis_code") or "").strip(),
        )
        role_groups[key].append(row)
    role_rows = []
    for (encounter, system, code), group in sorted(role_groups.items()):
        first = group[0]
        sequences = sorted({(x.get("source_diagnosis_sequence_number") or "").strip() for x in group if (x.get("source_diagnosis_sequence_number") or "").strip()})
        displays = sorted({(x.get("source_diagnosis_display") or "").strip() for x in group if (x.get("source_diagnosis_display") or "").strip()})
        role_rows.append({
            "sample_id": first.get("sample_id", ""),
            "patient_group_id": first.get("patient_group_id", ""),
            "source_encounter_id": encounter,
            "source_code_system": system,
            "source_code": code,
            "source_display": " | ".join(displays),
            "sequence_number": ";".join(sequences),
            "sequence_number_is_1_hint_only": str("1" in sequences),
            "target_role": "needs_review",
            "role_rationale": "",
            "reviewed_by": "",
            "reviewed_at": "",
        })
    role_cols = [
        "sample_id", "patient_group_id", "source_encounter_id", "source_code_system", "source_code",
        "source_display", "sequence_number", "sequence_number_is_1_hint_only", "target_role",
        "role_rationale", "reviewed_by", "reviewed_at",
    ]
    write_csv(ROLE_REVIEW, role_cols, role_rows)

    pack_summary = {
        "created_at_utc": now_utc(),
        "source_dataset": audit.get("dataset", "MIMIC-IV-ED"),
        "source_dataset_version": audit.get("dataset_version", "2.2"),
        "source_access": source_access,
        "encounter_rows": len(feature_rows),
        "diagnosis_rows": len(diagnosis_rows),
        "temperature_rows_requiring_review": len(temperature_rows),
        "unique_chief_complaint_phrases": len(complaint_rows),
        "inherited_symptom_features_requiring_review": len(feature_review_rows),
        "unique_icd_system_code_pairs_requiring_review": len(code_review_rows),
        "encounter_diagnosis_role_rows_requiring_review": len(role_rows),
        "multiple_diagnosis_policy": "One explicitly reviewed primary target per included encounter. Other codes remain secondary in the long-format diagnosis source table. Never select primary by seq_num automatically.",
        "status": "review_required_not_final_training_data",
    }
    write_json(PACK_AUDIT, pack_summary)

    protocol = """# Multimodal V2 Phase 2 review protocol

## Scope and safety

This review pack is built from the existing importer staging files. It does not create clinical mappings, convert temperature automatically, train a model, or change the active model. Keep the original staging CSVs unchanged.

## Decisions used by the current V2 multiclass contract

1. **Temperature:** the MIMIC-IV-ED triage documentation describes temperature in degrees Fahrenheit and warns that some values may be incorrectly documented as Celsius. The review sheet leaves `approved_source_unit` blank for every row. A reviewer must establish the unit from permitted source evidence; only explicit `F` or `C` approvals are converted. Formula: `C = (F - 32) * 5 / 9`; already-Celsius values are retained. Unresolved values must be marked excluded and stay blank.
2. **Chief complaint:** map an exact phrase to one or more approved canonical symptom keys only when the phrase explicitly supports those symptoms. The model input uses presence-only extraction: mapped features become `1`; every unmentioned feature remains blank/unknown, never `0`.
3. **Inherited symptoms:** all 126 inherited definitions and normalized keys require review. Use `review_status=approved` only when a reviewed definition and canonical key are justified. Use `review_status=excluded` when a feature is ambiguous, out of scope, or not suitable for this cross-dataset model; leave its approved canonical key blank and document the exclusion rationale in `clinical_review_basis`. Both decisions require reviewer and date. A column name or old normalized key is not itself a reviewed clinical definition.
4. **ICD mapping:** map using the pair `(source_code_system, source_code)`. ICD-9-CM and ICD-10-CM are distinct namespaces. Keep leading zeros and code strings intact. Each code must be approved for research or explicitly excluded.
5. **Multiple diagnoses:** the current candidate is a multiclass, one-target-per-encounter pipeline. Select exactly one `primary_target` per included encounter after review. Set other codes to `secondary_only` or `exclude`. The importer’s `seq_num=1` flag is an informational hint only, never an automatic primary selection. If no defensible primary target exists, mark all codes `exclude`; that encounter will not enter the single-target dataset. The original long-format diagnosis table preserves all codes.
6. **Label provenance:** MIMIC ED diagnoses are billed after ED discharge. The final target remains `coded_discharge_proxy`, even when mapped and approved for research. It is not a clinician-confirmed diagnosis. Evaluate proxy-label results separately from clinician-confirmed labels.

## Complete these review CSVs

- `temperature_unit_review.csv`: set approved source unit to `F` or `C`, add evidence reference, review status `approved` or `excluded`, reviewer and date.
- `chief_complaint_symptom_review.csv`: set `canonical_symptom_keys_json` to a JSON array of approved keys (for example `[]` only when reviewed as no mappable symptom); use status `approved`, `no_mappable_symptom`, or `excluded`; add rationale, reviewer and date.
- `inherited_symptom_feature_review.csv`: review all 126 rows; set status `approved` with reviewed definition and unique canonical key, or `excluded` with a clear exclusion rationale. Both require reviewer and date. Excluded features remain as blank CSV columns but are disabled in the V2 schema.
- `icd_disease_code_mapping_review.csv`: set canonical ID/name for mapped codes and status `approved_for_research`; use `excluded` for codes that must not be targets; record the authoritative codebook/terminology reference and reviewer/date.
- `diagnosis_encounter_target_review.csv`: for every code row choose `primary_target`, `secondary_only`, or `exclude`; add rationale, reviewer and date. Exactly one primary is required per included encounter.

Dates should be ISO 8601 (`YYYY-MM-DD`). JSON arrays must use double quotes. Do not edit source staging data to make reviews pass.

## Run commands (from `src/backend`)

```powershell
python ml\\complete_multimodal_v2_phase2.py --build-review-pack
# Complete the review CSVs in ml/data/multimodal_v2/phase2_review/
python ml\\complete_multimodal_v2_phase2.py --finalize
python ml\\prepare_multimodal_v2.py --validate ml\\data\\multimodal_v2\\multimodal_v2_training.csv
```

`--finalize` also invokes the validator and writes an audit. A structural PASS means the CSV meets the contract; it does not mean clinical validation, generalisability, regulatory approval, or permission for clinical deployment.
"""
    PROTOCOL.parent.mkdir(parents=True, exist_ok=True)
    PROTOCOL.write_text(protocol, encoding="utf-8")

    print("PHASE 2 REVIEW PACK CREATED")
    print(f"Encounter rows: {len(feature_rows)}")
    print(f"Diagnosis rows: {len(diagnosis_rows)}")
    print(f"Temperature rows to review: {len(temperature_rows)}")
    print(f"Unique complaint phrases to review: {len(complaint_rows)}")
    print(f"Inherited symptom definitions to review: {len(feature_review_rows)}")
    print(f"Unique ICD system/code pairs to review: {len(code_review_rows)}")
    print(f"Encounter diagnosis roles to review: {len(role_rows)}")
    print(f"Review files: {REVIEW}")
    print("No mappings or temperature units were guessed. Training dataset was not created.")
    return 0


def require_review_metadata(row: dict[str, str], description: str) -> None:
    if not (row.get("reviewed_by") or "").strip():
        raise ValueError(f"{description}: reviewed_by is required")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", (row.get("reviewed_at") or "").strip()):
        raise ValueError(f"{description}: reviewed_at must be YYYY-MM-DD")


def finalize() -> int:
    features = read_csv(FEATURES_PATH)
    diagnoses = read_csv(DIAGNOSES_PATH)
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8")) if AUDIT_PATH.exists() else {}
    if audit.get("partial_import"):
        raise ValueError("Importer audit marks this as a partial import. Re-import the full intended dataset before finalization.")

    # Build and verify approved feature dictionary (must be exactly all 126 features).
    feature_review = read_csv(FEATURE_REVIEW)
    feature_by_name = {r.get("legacy_dataset_column", ""): r for r in feature_review}
    required_features = {x["dataset_column"] for x in get_symptom_features()}
    if len(feature_review) != 126 or set(feature_by_name) != required_features:
        raise ValueError("The symptom feature review sheet must contain exactly one row for each of the 126 legacy features. Rebuild the review pack if necessary.")
    canonical_to_column: dict[str, str] = {}
    excluded_feature_names: set[str] = set()
    for name, row in feature_by_name.items():
        status = (row.get("review_status") or "").strip().lower()
        if status not in {"approved", "excluded"}:
            raise ValueError(
                f"Symptom feature {name}: review_status must be 'approved' or 'excluded'; "
                f"current value is {status or '(blank)'}"
            )
        if not (row.get("clinical_review_basis") or "").strip():
            raise ValueError(
                f"Symptom feature {name}: clinical_review_basis is required for both approval and exclusion"
            )
        require_review_metadata(row, f"Symptom feature {name}")
        key = (row.get("approved_canonical_symptom_key") or "").strip()
        if status == "approved":
            if not (row.get("reviewed_definition") or "").strip():
                raise ValueError(f"Symptom feature {name}: reviewed_definition is required when approved")
            if not key or key in canonical_to_column:
                raise ValueError(f"Symptom feature {name}: canonical key is blank or duplicated ({key!r})")
            canonical_to_column[key] = name
        else:
            if key:
                raise ValueError(
                    f"Symptom feature {name}: excluded features must leave approved_canonical_symptom_key blank"
                )
            excluded_feature_names.add(name)

    if not canonical_to_column:
        raise ValueError("No inherited symptom features are approved. Approve at least one reviewed feature or do not create a multimodal symptom dataset.")

    # Chief-complaint phrase mappings.
    complaint_review = read_csv(COMPLAINT_REVIEW)
    expected_phrases = {norm_phrase(r.get("chief_complaint_text", "")) for r in features if (r.get("chief_complaint_text") or "").strip()}
    complaint_map: dict[str, list[str]] = {}
    valid_complaint_statuses = {"approved", "no_mappable_symptom", "excluded"}
    for i, row in enumerate(complaint_review, start=2):
        key = (row.get("normalized_phrase_key") or "").strip()
        status = (row.get("review_status") or "").strip()
        if not key or key in complaint_map:
            raise ValueError(f"Chief complaint review row {i}: empty/duplicate normalized phrase")
        if status not in valid_complaint_statuses:
            raise ValueError(f"Chief complaint {row.get('source_phrase_example')!r}: review_status must be one of {sorted(valid_complaint_statuses)}")
        require_review_metadata(row, f"Chief complaint {row.get('source_phrase_example')!r}")
        if not (row.get("mapping_rationale") or "").strip():
            raise ValueError(f"Chief complaint {row.get('source_phrase_example')!r}: mapping_rationale is required")
        keys = parse_json_array(row.get("canonical_symptom_keys_json", ""), "canonical_symptom_keys_json", i)
        if status == "approved":
            if not keys:
                raise ValueError(f"Chief complaint {row.get('source_phrase_example')!r}: approved mapping must contain at least one canonical key")
            unknown = [k for k in keys if not isinstance(k, str) or k not in canonical_to_column]
            if unknown:
                raise ValueError(f"Chief complaint {row.get('source_phrase_example')!r}: keys not found in approved feature list: {unknown}")
        elif keys:
            raise ValueError(f"Chief complaint {row.get('source_phrase_example')!r}: non-approved mapping must have an empty JSON array")
        complaint_map[key] = keys if status == "approved" else []
    if set(complaint_map) != expected_phrases:
        missing = sorted(expected_phrases - set(complaint_map))
        extra = sorted(set(complaint_map) - expected_phrases)
        raise ValueError(f"Chief complaint review rows do not match staging phrases. Missing={missing[:5]}, extra={extra[:5]}")

    # Per-raw-temperature decisions. A source unit is mandatory for every nonblank source value.
    temp_review = read_csv(TEMP_REVIEW)
    expected_temperature_ids = {r.get("sample_id", "") for r in features if (r.get("temperature_source_value") or "").strip()}
    temp_map: dict[str, str] = {}
    temp_statuses = {"approved", "excluded"}
    for i, row in enumerate(temp_review, start=2):
        sid = (row.get("sample_id") or "").strip()
        if not sid or sid in temp_map:
            raise ValueError(f"Temperature review row {i}: empty/duplicate sample_id")
        status = (row.get("review_status") or "").strip()
        unit = (row.get("approved_source_unit") or "").strip().upper()
        if status not in temp_statuses:
            raise ValueError(f"Temperature {sid}: review_status must be approved or excluded")
        require_review_metadata(row, f"Temperature {sid}")
        if status == "approved":
            if unit not in {"F", "C"}:
                raise ValueError(f"Temperature {sid}: approved_source_unit must be F or C")
            if not (row.get("unit_evidence_reference") or "").strip():
                raise ValueError(f"Temperature {sid}: unit_evidence_reference is required")
        elif unit:
            raise ValueError(f"Temperature {sid}: excluded row must not have an approved unit")
        temp_map[sid] = unit if status == "approved" else "EXCLUDED"
    if set(temp_map) != expected_temperature_ids:
        missing = sorted(expected_temperature_ids - set(temp_map))
        extra = sorted(set(temp_map) - expected_temperature_ids)
        raise ValueError(f"Temperature review rows do not match staging values. Missing={missing[:5]}, extra={extra[:5]}")

    # Diagnosis code map uses (code system, code) so ICD-9 and ICD-10 never collide.
    code_review = read_csv(CODE_REVIEW)
    code_map: dict[tuple[str, str], dict[str, str]] = {}
    for i, row in enumerate(code_review, start=2):
        key = ((row.get("source_code_system") or "").strip(), (row.get("source_code") or "").strip())
        if not all(key) or key in code_map:
            raise ValueError(f"ICD mapping row {i}: empty/duplicate code system + code key")
        status = (row.get("review_status") or "").strip()
        if status not in {"approved_for_research", "excluded"}:
            raise ValueError(f"ICD {key}: review_status must be approved_for_research or excluded")
        require_review_metadata(row, f"ICD code {key}")
        if not (row.get("mapping_source_reference") or "").strip():
            raise ValueError(f"ICD code {key}: mapping_source_reference is required")
        if status == "approved_for_research":
            if not (row.get("canonical_disease_id") or "").strip() or not (row.get("canonical_disease_name") or "").strip():
                raise ValueError(f"ICD code {key}: approved mapping requires canonical_disease_id and name")
        code_map[key] = row

    # Per encounter-code role decisions. Exactly one primary target for every included encounter.
    role_review = read_csv(ROLE_REVIEW)
    role_map: dict[tuple[str, str, str], dict[str, str]] = {}
    roles_by_encounter: dict[str, list[dict[str, str]]] = defaultdict(list)
    allowed_roles = {"primary_target", "secondary_only", "exclude"}
    for i, row in enumerate(role_review, start=2):
        encounter = (row.get("source_encounter_id") or "").strip()
        code_key = ((row.get("source_code_system") or "").strip(), (row.get("source_code") or "").strip())
        seq = (row.get("sequence_number") or "").strip()
        k = (encounter, code_key[0], code_key[1])
        if not encounter or not all(code_key) or k in role_map:
            raise ValueError(f"Diagnosis role row {i}: empty or duplicate encounter/code key")
        role = (row.get("target_role") or "").strip()
        if role not in allowed_roles:
            raise ValueError(f"Diagnosis role {k}: choose primary_target, secondary_only, or exclude")
        require_review_metadata(row, f"Diagnosis role {k}")
        if not (row.get("role_rationale") or "").strip():
            raise ValueError(f"Diagnosis role {k}: role_rationale is required")
        code_mapping = code_map.get(code_key)
        if code_mapping is None:
            raise ValueError(f"Diagnosis role {k}: code is missing from ICD mapping review")
        if role == "primary_target" and code_mapping.get("review_status") != "approved_for_research":
            raise ValueError(f"Diagnosis role {k}: a primary target must have an approved_for_research ICD mapping")
        role_map[k] = row
        roles_by_encounter[encounter].append(row)

    feature_by_id = {r.get("sample_id", ""): r for r in features}
    diagnosis_sample_by_encounter: dict[str, str] = {}
    for row in diagnoses:
        enc = row.get("source_encounter_id", "")
        diagnosis_sample_by_encounter.setdefault(enc, row.get("sample_id", ""))
        code_key = ((row.get("source_diagnosis_code_system") or "").strip(), (row.get("source_diagnosis_code") or "").strip())
        role_key = (enc, code_key[0], code_key[1])
        if enc not in roles_by_encounter or role_key not in role_map:
            raise ValueError(f"Encounter {enc}: missing diagnosis role decision for code {code_key}")

    primary_by_encounter: dict[str, dict[str, str]] = {}
    excluded_encounters = []
    for encounter, rows in roles_by_encounter.items():
        primary = [r for r in rows if r.get("target_role") == "primary_target"]
        if not primary:
            if all(r.get("target_role") == "exclude" for r in rows):
                excluded_encounters.append(encounter)
                continue
            raise ValueError(f"Encounter {encounter}: select exactly one primary_target, or mark every diagnosis row exclude")
        if len(primary) != 1:
            raise ValueError(f"Encounter {encounter}: found {len(primary)} primary_target rows; exactly one is required")
        primary_by_encounter[encounter] = primary[0]

    # Template column order is authoritative and includes all 126 inherited features.
    with TEMPLATE_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        template_columns = next(csv.reader(f), [])
    if not template_columns:
        raise ValueError("Training template is empty or has no header. Run prepare_multimodal_v2.py first.")

    temperature_by_sample: dict[str, tuple[str, str]] = {}
    for row in features:
        sid = row.get("sample_id", "")
        raw = (row.get("temperature_source_value") or "").strip()
        if raw:
            if sid not in temp_map:
                raise ValueError(f"Temperature {sid}: no review row exists")
            unit = temp_map[sid]
            if unit == "EXCLUDED":
                temperature_by_sample[sid] = ("", "excluded")
            else:
                value = float(raw)
                celsius = (value - 32.0) * 5.0 / 9.0 if unit == "F" else value
                temperature_by_sample[sid] = (f"{celsius:.2f}", "approved")
        else:
            temperature_by_sample[sid] = ("", "missing")

    final_rows: list[dict[str, str]] = []
    for encounter, primary in primary_by_encounter.items():
        sid = primary.get("sample_id", "")
        source = feature_by_id.get(sid)
        if source is None:
            raise ValueError(f"Primary diagnosis {encounter}: no matching encounter feature row for sample_id {sid}")
        code_key = ((primary.get("source_code_system") or "").strip(), (primary.get("source_code") or "").strip())
        mapped = code_map[code_key]
        out = {col: "" for col in template_columns}
        for col in template_columns:
            if col in source:
                out[col] = source.get(col, "")
        out["temperature_c"] = temperature_by_sample.get(sid, ("", ""))[0]
        out["source_diagnosis_code"] = code_key[1]
        out["source_diagnosis_code_system"] = code_key[0]
        out["source_diagnosis_display"] = primary.get("source_display", "")
        out["canonical_disease_id"] = mapped.get("canonical_disease_id", "")
        out["canonical_disease_name"] = mapped.get("canonical_disease_name", "")
        out["label_source"] = "coded_discharge_proxy"
        out["label_status"] = "approved_for_research"
        out["is_primary_diagnosis"] = "true"
        out["label_recorded_at"] = ""  # source table does not provide a precise coding timestamp

        phrase = norm_phrase(source.get("chief_complaint_text", ""))
        if phrase and phrase not in complaint_map:
            raise ValueError(f"Chief complaint {source.get('chief_complaint_text')!r}: missing review decision")
        mapped_keys = complaint_map.get(phrase, [])
        for canonical_key in mapped_keys:
            feature_name = canonical_to_column.get(canonical_key)
            if feature_name:
                out[feature_name] = "1"  # presence only; unmentioned symptoms remain unknown/blank
        final_rows.append(out)

    if not final_rows:
        raise ValueError("No encounters have a reviewed primary target; no final training dataset can be produced")

    # Synchronize the V2 schema with reviewer decisions. Excluded features remain as
    # blank columns for CSV compatibility, but are explicitly disabled as model inputs.
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    symptom_schema = schema.get("features", {}).get("symptoms", {})
    schema_columns = symptom_schema.get("columns", [])
    schema_by_name = {item.get("feature_name"): item for item in schema_columns if isinstance(item, dict)}
    if set(schema_by_name) != required_features:
        raise ValueError("V2 schema symptom columns do not match the 126 reviewed legacy feature names")

    for name, item in schema_by_name.items():
        review = feature_by_name[name]
        status = (review.get("review_status") or "").strip().lower()
        if status == "approved":
            item["canonical_key"] = (review.get("approved_canonical_symptom_key") or "").strip()
            item["source_mapping_status"] = "clinically_reviewed_approved"
            item["default_model_input"] = True
            item.pop("exclusion_reason", None)
        else:
            item["canonical_key"] = None
            item["source_mapping_status"] = "excluded_after_clinical_review"
            item["default_model_input"] = False
            item["exclusion_reason"] = (review.get("clinical_review_basis") or "").strip()

    symptom_schema["active_feature_count"] = len(canonical_to_column)
    symptom_schema["excluded_feature_count"] = len(excluded_feature_names)
    symptom_schema["feature_review_status"] = "reviewed_with_explicit_inclusions_and_exclusions"
    schema_backup = SCHEMA_PATH.with_name(
        SCHEMA_PATH.name + ".phase2-review-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    )
    shutil.copy2(SCHEMA_PATH, schema_backup)
    write_json(SCHEMA_PATH, schema)

    write_csv(FINAL_DATASET, template_columns, final_rows)

    # Invoke the project validator. It checks the symptoms-plus-vitals contract, required labels, and numeric/binary values.
    command = [sys.executable, str(PREPARE_SCRIPT), "--validate", str(FINAL_DATASET)]
    result = subprocess.run(command, cwd=str(BACKEND_ROOT), capture_output=True, text=True)
    validator_output = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")
    final_summary = {
        "created_at_utc": now_utc(),
        "dataset_path": str(FINAL_DATASET.relative_to(BACKEND_ROOT)),
        "source_encounters": len(features),
        "included_encounters": len(final_rows),
        "excluded_encounters_without_primary_target": len(excluded_encounters),
        "approved_symptom_feature_count": len(canonical_to_column),
        "excluded_symptom_feature_count": len(excluded_feature_names),
        "primary_label_source": "coded_discharge_proxy",
        "multiple_diagnosis_policy": "One reviewer-selected primary target per encounter; remaining code rows are retained as secondary/excluded in the diagnosis source file; seq_num is never used to auto-select.",
        "temperature_conversion": "Per-row reviewer-approved F or C only; F to C formula (F - 32) * 5 / 9; no magnitude heuristic or silent default.",
        "symptom_encoding": "Reviewed chief-complaint phrase mappings are used only during preprocessing to set approved symptom indicators to 1; raw complaint text is not included in the final training CSV; unmentioned features remain blank/unknown.",
        "proxy_labels_separate_from_clinician_confirmed": True,
        "structural_validator_exit_code": result.returncode,
        "structural_validator_output": validator_output,
        "data_preparation_complete": result.returncode == 0,
        "clinical_validation_complete": False,
        "approved_for_clinical_use": False,
    }
    write_json(FINAL_AUDIT, final_summary)
    print(validator_output)
    if result.returncode != 0:
        print("Final CSV was written, but project structural validation FAILED. See errors above and audit JSON.")
        return result.returncode
    print("PHASE 2 DATA PREPARATION COMPLETE: STRUCTURAL VALIDATION PASSED.")
    print(f"Final dataset: {FINAL_DATASET}")
    print(f"Audit: {FINAL_AUDIT}")
    print("This is research candidate data with coded-discharge proxy labels, not clinically validated or deployment-approved data.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or finalize IntelliTriage Multimodal V2 Phase 2 data reviews.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build-review-pack", action="store_true", help="Create review CSVs from the existing staging outputs.")
    group.add_argument("--finalize", action="store_true", help="Validate completed review sheets and create the V2 one-row-per-encounter CSV.")
    args = parser.parse_args()
    try:
        return build_review_pack() if args.build_review_pack else finalize()
    except Exception as exc:
        print(f"PHASE 2 ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
