#!/usr/bin/env python3
"""Create IntelliTriage Multimodal V2 schema and empty data-preparation templates.

This tool does not download clinical datasets, create synthetic patient rows, train a
model, or modify the active IntelliTriage model. It derives the existing symptom
feature names from ml/disease_feature_schema.json and creates a separate V2 contract.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_PATH = Path(__file__).resolve()
BACKEND_ROOT = SCRIPT_PATH.parents[1]  # .../src/backend
ML_ROOT = BACKEND_ROOT / "ml"
LEGACY_SCHEMA = ML_ROOT / "disease_feature_schema.json"
LEGACY_DATA = ML_ROOT / "data" / "symbipredict_2022.csv"

SCHEMA_PATH = ML_ROOT / "schemas" / "multimodal_v2_feature_schema.json"
DATA_DIR = ML_ROOT / "data" / "multimodal_v2"
TRAINING_TEMPLATE = DATA_DIR / "multimodal_v2_training_template.csv"
DISEASE_MAPPING_TEMPLATE = DATA_DIR / "disease_label_mapping_template.csv"
SYMPTOM_MAPPING_TEMPLATE = DATA_DIR / "symptom_mapping_template.csv"
MIMIC_MAPPING_PATH = ML_ROOT / "sources" / "mimic_iv_ed_source_mapping.json"
README_PATH = ML_ROOT / "docs" / "MULTIMODAL_V2_DATA_PREPARATION.md"

METADATA_COLUMNS = [
    "sample_id",
    "patient_group_id",
    "dataset_source",
    "dataset_version",
    "source_encounter_id",
    "index_time",
]
DEMOGRAPHIC_COLUMNS = ["age_years", "recorded_sex"]
TEXT_COLUMNS = ["chief_complaint_text"]
VITAL_COLUMNS = [
    "temperature_c",
    "heart_rate_bpm",
    "respiratory_rate_per_min",
    "oxygen_saturation_percent",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "pain_score_0_10",
]
HISTORY_COLUMNS = ["medical_history_codes_json", "medical_history_as_of_time", "medical_history_source"]
LABEL_COLUMNS = [
    "source_diagnosis_code",
    "source_diagnosis_code_system",
    "source_diagnosis_display",
    "canonical_disease_id",
    "canonical_disease_name",
    "label_source",
    "label_status",
    "is_primary_diagnosis",
    "label_recorded_at",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_legacy_symptoms() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not LEGACY_SCHEMA.exists():
        raise FileNotFoundError(
            f"Required existing schema not found: {LEGACY_SCHEMA}\n"
            "Run this script from the project copy where ml/disease_feature_schema.json exists."
        )

    with LEGACY_SCHEMA.open("r", encoding="utf-8") as handle:
        old = json.load(handle)

    old_features = old.get("input_features")
    if not isinstance(old_features, list):
        raise ValueError("Legacy schema does not contain an input_features list.")

    symptoms = [
        item for item in old_features
        if isinstance(item, dict)
        and item.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    excluded_context = [
        item for item in old_features
        if isinstance(item, dict)
        and item.get("input_source") != "visit_symptoms_or_clinical_observations"
    ]

    names = [item.get("dataset_column") for item in symptoms]
    if not symptoms or any(not isinstance(name, str) or not name for name in names):
        raise ValueError("No valid symptom features could be extracted from the legacy schema.")
    if len(names) != len(set(names)):
        raise ValueError("Duplicate symptom dataset_column names found in the legacy schema.")

    if LEGACY_DATA.exists():
        with LEGACY_DATA.open("r", encoding="utf-8-sig", newline="") as handle:
            header = next(csv.reader(handle), [])
        missing = sorted(set(names) - set(header))
        if missing:
            raise ValueError(
                "Some schema symptom columns are missing from SymbiPredict CSV: "
                + ", ".join(missing[:12])
            )
    return symptoms, excluded_context


def build_schema(symptoms: list[dict[str, Any]], excluded_context: list[dict[str, Any]]) -> dict[str, Any]:
    symptom_features = []
    for item in symptoms:
        symptom_features.append({
            "feature_name": item["dataset_column"],
            "canonical_key": item.get("normalized_input_key"),
            "data_type": "nullable_binary",
            "allowed_values": [0, 1, None],
            "value_semantics": {
                "1": "Symptom/observation recorded as present",
                "0": "Symptom/observation explicitly recorded as absent",
                "null": "Unknown, not asked, not recorded, or unavailable; never silently convert to 0",
            },
            "source_mapping_status": "inherited_from_existing_symbipredict_schema",
            "default_model_input": True,
        })

    return {
        "schema_id": "intellitriage_multimodal_v2",
        "schema_version": "intellitriage-multimodal-v2-feature-schema-1.0.0",
        "model_version": "intellitriage-multimodal-research-v2",
        "lifecycle_status": "research_only_not_approved_for_clinical_use",
        "created_at_utc": utc_now(),
        "purpose": (
            "A separate data contract for research candidate training using symptoms, "
            "prediction-time vital signs, and documented pre-index medical history."
        ),
        "target_definition": {
            "training_target_column": "canonical_disease_id",
            "display_column": "canonical_disease_name",
            "source_label_fields": [
                "source_diagnosis_code", "source_diagnosis_code_system", "source_diagnosis_display"
            ],
            "allowed_label_sources": [
                "clinician_confirmed",
                "adjudicated_research",
                "coded_discharge_proxy",
                "source_dataset_label",
            ],
            "allowed_label_statuses": ["approved_for_research", "needs_review", "excluded"],
            "training_policy": (
                "Only rows with a reviewed canonical disease mapping and label_status="
                "approved_for_research may enter a research training run. Keep coded discharge "
                "proxy labels identifiable and report performance separately from clinician-confirmed labels."
            ),
            "not_a_diagnosis": True,
        },
        "record_and_split_metadata": {
            "columns": METADATA_COLUMNS,
            "unique_row_key": "sample_id",
            "patient_grouping_key": "patient_group_id",
            "group_split_required": True,
            "patient_group_id_policy": (
                "Stable pseudonymous patient key used only for grouping across encounters. "
                "Do not place direct identifiers or raw account details in the modelling export."
            ),
            "index_time_policy": (
                "All model input features must have been available at or before index_time. "
                "The diagnosis label may be recorded later and must never be used as an input."
            ),
        },
        "features": {
            "demographics": [
                {"feature_name": "age_years", "data_type": "numeric_nullable", "unit": "years", "default_model_input": "candidate_subject_to_fairness_review"},
                {"feature_name": "recorded_sex", "data_type": "categorical_nullable", "default_model_input": "candidate_subject_to_fairness_review"},
            ],
            "chief_complaint": [
                {"feature_name": "chief_complaint_text", "data_type": "text_nullable", "default_model_input": False,
                 "requirements": ["Remove/retain no direct identifiers", "Review source-specific de-identification", "Add reviewed phrase-to-symptom mappings before use"]}
            ],
            "symptoms": {
                "feature_count": len(symptom_features),
                "missingness_semantics": "null means unknown/not documented, not absent",
                "columns": symptom_features,
            },
            "vital_signs": [
                {"feature_name": "temperature_c", "data_type": "numeric_nullable", "unit": "degC", "default_model_input": True},
                {"feature_name": "heart_rate_bpm", "data_type": "numeric_nullable", "unit": "beats/min", "default_model_input": True},
                {"feature_name": "respiratory_rate_per_min", "data_type": "numeric_nullable", "unit": "breaths/min", "default_model_input": True},
                {"feature_name": "oxygen_saturation_percent", "data_type": "numeric_nullable", "unit": "%", "default_model_input": True},
                {"feature_name": "systolic_bp_mmhg", "data_type": "numeric_nullable", "unit": "mmHg", "default_model_input": True},
                {"feature_name": "diastolic_bp_mmhg", "data_type": "numeric_nullable", "unit": "mmHg", "default_model_input": True},
                {"feature_name": "pain_score_0_10", "data_type": "numeric_nullable", "unit": "0-10 scale", "default_model_input": "only_after_source_scale_validation"},
            ],
            "medical_history": [
                {"feature_name": "medical_history_codes_json", "data_type": "json_array_string_nullable",
                 "item_shape": {"code_system": "string", "code": "string"},
                 "default_model_input": "only_after_code_mapping_and_clinical_privacy_review",
                 "temporal_rule": "Include only conditions documented before or at index_time."},
                {"feature_name": "medical_history_as_of_time", "data_type": "datetime_nullable", "default_model_input": False},
                {"feature_name": "medical_history_source", "data_type": "string_nullable", "default_model_input": False},
            ],
        },
        "labels_and_provenance": {
            "columns": LABEL_COLUMNS,
            "label_source_definitions": {
                "clinician_confirmed": "Diagnosis explicitly confirmed by a treating clinician and linked to this encounter.",
                "adjudicated_research": "Label reviewed under a documented research adjudication process.",
                "coded_discharge_proxy": "Administrative/coded discharge diagnosis; proxy label, not automatically clinical ground truth.",
                "source_dataset_label": "Diagnosis label supplied by a dataset; provenance and limitations must be documented.",
            },
            "mapping_rule": "Map source diagnosis codes/labels to canonical_disease_id using the reviewed disease mapping file; no fuzzy auto-mapping for training.",
        },
        "data_quality_and_leakage_rules": [
            "Never synthesize patient records, symptoms, vital signs, history, or diagnosis labels to increase dataset size.",
            "Do not treat an undocumented symptom as absent; preserve it as null/unknown.",
            "All features must be measured or documented no later than index_time.",
            "Do not use diagnosis fields, post-index observations, ED acuity, discharge disposition, treatment, or outcomes as disease-model inputs.",
            "Keep patient_group_id together across train/validation/test splits.",
            "Deduplicate or explicitly resolve repeated encounters and repeated patient records before evaluation.",
            "Keep dataset-source and label-source metrics separate; do not hide source domain differences.",
            "Do not include sensitive history fields unless necessity, permissions, and clinical/privacy review are documented.",
            "Do not use ML scores to assign RED/YELLOW/GREEN triage urgency.",
        ],
        "legacy_context_features_not_enabled_by_default": [
            {
                "dataset_column": item.get("dataset_column"),
                "normalized_input_key": item.get("normalized_input_key"),
                "input_source": item.get("input_source"),
                "status": "excluded_pending_clinical_privacy_review",
            }
            for item in excluded_context
        ],
        "existing_symptom_baseline": {
            "source_schema": "ml/disease_feature_schema.json",
            "source_dataset": "ml/data/symbipredict_2022.csv",
            "symptom_features_inherited": len(symptom_features),
            "note": "This baseline source has symptoms and labels, not the measured vital-sign and medical-history coverage required for multimodal training.",
        },
    }


def mimic_mapping() -> dict[str, Any]:
    return {
        "dataset": "MIMIC-IV-ED",
        "version_reference": "2.2",
        "official_page": "https://physionet.org/content/mimic-iv-ed/2.2/",
        "access_note": "Credentialed PhysioNet access, required human-subjects training, and a signed dataset Data Use Agreement are required. Each intended user must have appropriate access; do not share restricted files.",
        "candidate_source_mapping": [
            {"source_table": "edstays", "source_column": "subject_id", "target_column": "patient_group_id", "transformation": "Create a stable pseudonymous grouping key; keep any secret/salt outside the repository and do not export direct identifiers."},
            {"source_table": "edstays", "source_column": "stay_id", "target_column": "source_encounter_id", "transformation": "Preserve as dataset-local encounter key."},
            {"source_table": "edstays", "source_column": "intime", "target_column": "index_time", "transformation": "Closest available approximation to triage time; the triage table itself has no timestamp. Document this approximation."},
            {"source_table": "triage", "source_column": "temperature", "target_column": "temperature_c", "transformation": "Confirm the source unit from the downloaded data dictionary/metadata, convert to degrees Celsius, and document the conversion; do not assume a unit."},
            {"source_table": "triage", "source_column": "heartrate", "target_column": "heart_rate_bpm", "transformation": "Numeric value in beats/min."},
            {"source_table": "triage", "source_column": "resprate", "target_column": "respiratory_rate_per_min", "transformation": "Numeric value in breaths/min."},
            {"source_table": "triage", "source_column": "o2sat", "target_column": "oxygen_saturation_percent", "transformation": "Numeric percentage."},
            {"source_table": "triage", "source_column": "sbp", "target_column": "systolic_bp_mmhg", "transformation": "Numeric value in mmHg."},
            {"source_table": "triage", "source_column": "dbp", "target_column": "diastolic_bp_mmhg", "transformation": "Numeric value in mmHg."},
            {"source_table": "triage", "source_column": "pain", "target_column": "pain_score_0_10", "transformation": "Parse only values validated to be on the 0-10 scale; retain nonnumeric entries as missing and count them in the audit."},
            {"source_table": "triage", "source_column": "chiefcomplaint", "target_column": "chief_complaint_text", "transformation": "Treat as text requiring PHI/de-identification review and reviewed symptom phrase mapping before model use."},
            {"source_table": "diagnosis", "source_columns": ["icd_code", "icd_version", "icd_title"], "target_columns": ["source_diagnosis_code", "source_diagnosis_code_system", "source_diagnosis_display"], "transformation": "Join by stay_id. Label is a coded diagnosis determined after ED discharge for billing; set label_source=coded_discharge_proxy and label_status=needs_review until reviewed and mapped."},
        ],
        "do_not_use_as_model_inputs": [
            "diagnosis table fields or canonical disease label",
            "triage.acuity (separate urgency field; not a disease predictor input)",
            "edstays.disposition (known after the index assessment)",
            "medications, medication administration, and other post-index events",
            "vitalsign rows recorded after index_time",
            "any discharge, treatment, or outcome information recorded after index_time",
        ],
        "history_note": "Prior diagnoses may be derived only from records demonstrably available before the current index_time. Do not use the current encounter's discharge diagnosis as medical history.",
        "known_limitations": [
            "MIMIC-IV-ED represents one US academic medical centre and is not a substitute for local validation in Indian care settings.",
            "Triage has no timestamp; edstays.intime is an approximation.",
            "Diagnosis rows are coded after ED discharge for billing and are proxy labels, not automatically clinician-confirmed ground truth.",
            "Not every visit has every vital sign or a structured symptom list.",
        ],
    }


def disease_mapping_rows() -> list[dict[str, str]]:
    """Seed the mapping worksheet with the legacy dataset labels, never with guessed IDs."""
    if not LEGACY_DATA.exists():
        return []
    labels: set[str] = set()
    with LEGACY_DATA.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if "Prognosis" not in (reader.fieldnames or []):
            return []
        for row in reader:
            label = (row.get("Prognosis") or "").strip()
            if label:
                labels.add(label)
    return [
        {
            "source_dataset": "symbipredict_2022",
            "source_code_system": "SymbiPredict_Prognosis_Label",
            "source_code": label,
            "source_display": label,
            "canonical_disease_id": "",
            "canonical_disease_name": "",
            "mapping_method": "",
            "review_status": "needs_review",
            "reviewed_by": "",
            "reviewed_at": "",
            "notes": "Legacy dataset label only. Assign a canonical disease ID after terminology and clinical review; do not assume synonym/code equivalence.",
        }
        for label in sorted(labels)
    ]


def symptom_mapping_rows(symptoms: list[dict[str, Any]]) -> list[dict[str, str]]:
    rows = []
    for item in symptoms:
        rows.append({
            "source_dataset": "symbipredict_2022",
            "source_field_or_phrase": str(item["dataset_column"]),
            "canonical_symptom_key": str(item.get("normalized_input_key") or ""),
            "mapping_status": "inherited_existing_schema_not_independently_clinically_reviewed",
            "reviewed_by": "",
            "reviewed_at": "",
            "notes": "Verify meaning and mapping before cross-dataset harmonisation.",
        })
    return rows


def write_json(path: Path, content: dict[str, Any], force: bool) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if not force:
            print(f"SKIP (already exists; preserved): {path.relative_to(BACKEND_ROOT)}")
            return False
        backup = path.with_name(path.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(path, backup)
        print(f"BACKUP: {backup.relative_to(BACKEND_ROOT)}")
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(content, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"CREATED: {path.relative_to(BACKEND_ROOT)}")
    return True


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]], force: bool) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if not force:
            print(f"SKIP (already exists; preserved): {path.relative_to(BACKEND_ROOT)}")
            return False
        backup = path.with_name(path.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(path, backup)
        print(f"BACKUP: {backup.relative_to(BACKEND_ROOT)}")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        if rows:
            writer.writerows(rows)
    print(f"CREATED: {path.relative_to(BACKEND_ROOT)} ({len(rows)} template rows)")
    return True


def build_readme(symptom_count: int) -> str:
    return f"""# IntelliTriage Multimodal V2 – data preparation\n\nThis is a separate research-only data contract. It does not alter or replace the current sparse symptom model.\n\n## Files created\n\n- `ml/schemas/multimodal_v2_feature_schema.json`: canonical V2 feature and label contract.\n- `ml/data/multimodal_v2/multimodal_v2_training_template.csv`: empty one-row-per-encounter template with {symptom_count} inherited symptom columns.\n- `ml/data/multimodal_v2/disease_label_mapping_template.csv`: mapping template from source diagnosis codes/labels to canonical disease IDs.\n- `ml/data/multimodal_v2/symptom_mapping_template.csv`: inherited symptom column mapping reference; these mappings still require review before cross-source use.\n- `ml/sources/mimic_iv_ed_source_mapping.json`: proposed MIMIC-IV-ED source mapping and leakage exclusions.\n\n## Run\n\nFrom `src/backend` with the project virtual environment active:\n\n```powershell\npython ml\\prepare_multimodal_v2.py\n```\n\nTo check a populated CSV later:\n\n```powershell\npython ml\\prepare_multimodal_v2.py --validate ml\\data\\multimodal_v2\\your_prepared_dataset.csv\n```\n\n## Row structure\n\nEach row represents one encounter at a defined prediction `index_time`. `patient_group_id` must be stable across all encounters for the same person so that all encounters from one person remain in a single validation split. Do not place direct identifiers in modelling exports.\n\n- Symptom columns: `1` = explicitly present, `0` = explicitly absent, blank = unknown/not documented. Never convert unknown to absent.\n- Vitals: convert to the units in the schema and use values available at or before `index_time` only.\n- Medical history: `medical_history_codes_json` is a JSON array of `{{"code_system":"...","code":"..."}}` objects. Include only history documented before or at `index_time`.\n- Target: `canonical_disease_id` must come from a reviewed mapping. Keep `label_source` and `label_status` populated.\n- Candidate training rows must have `label_status=approved_for_research`; proxy discharge codes must remain separately identifiable and separately evaluated.\n\n## MIMIC-IV-ED notes\n\nMIMIC-IV-ED includes ED stay, triage, vital-sign, medication reconciliation and coded diagnosis data. Its triage table includes temperature, heart rate, respiratory rate, oxygen saturation, blood pressure, pain and chief complaint. The triage table has no timestamp; `edstays.intime` is the closest available proxy. Coded diagnoses are determined after ED discharge for billing and must be treated as proxy labels rather than automatically confirmed clinical diagnoses. Do not use acuity, disposition, post-index observations, medications or outcomes as disease-model input features.\n\nMIMIC access is credentialed and requires the applicable human-subjects training and signed Data Use Agreement. Every team member who accesses restricted data must have their own permitted access. Do not commit or share restricted raw data through GitHub.\n\n## Important safeguards\n\n1. Do not create synthetic or invented patient rows to fill this template.\n2. Do not automatically equate missing symptoms with absent symptoms.\n3. Do not merge diagnosis labels across datasets by fuzzy text matching. Review source-code mappings and document ambiguity.\n4. Do not mix proxy coded labels with clinician-confirmed labels without separate source-level evaluation.\n5. Keep patient groups intact across splits; use a held-out patient-level test set and, where possible, external/local validation.\n6. Do not use ML scores to determine RED/YELLOW/GREEN urgency. Clinical urgency remains a separate reviewed workflow.\n7. Keep this candidate model separate from the live nurse-facing model until it passes independent validation and clinical review.\n"""


def create_files(force: bool = False) -> None:
    symptoms, excluded_context = read_legacy_symptoms()
    schema = build_schema(symptoms, excluded_context)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    training_columns = (
        METADATA_COLUMNS + DEMOGRAPHIC_COLUMNS + TEXT_COLUMNS + VITAL_COLUMNS
        + HISTORY_COLUMNS + LABEL_COLUMNS + [item["dataset_column"] for item in symptoms]
    )
    write_json(SCHEMA_PATH, schema, force)
    write_csv(TRAINING_TEMPLATE, training_columns, [], force)
    disease_rows = disease_mapping_rows()
    write_csv(
        DISEASE_MAPPING_TEMPLATE,
        ["source_dataset", "source_code_system", "source_code", "source_display",
         "canonical_disease_id", "canonical_disease_name", "mapping_method",
         "review_status", "reviewed_by", "reviewed_at", "notes"],
        disease_rows, force,
    )
    write_csv(
        SYMPTOM_MAPPING_TEMPLATE,
        ["source_dataset", "source_field_or_phrase", "canonical_symptom_key",
         "mapping_status", "reviewed_by", "reviewed_at", "notes"],
        symptom_mapping_rows(symptoms), force,
    )
    write_json(MIMIC_MAPPING_PATH, mimic_mapping(), force)
    readme = build_readme(len(symptoms))
    README_PATH.parent.mkdir(parents=True, exist_ok=True)
    if README_PATH.exists() and not force:
        print(f"SKIP (already exists; preserved): {README_PATH.relative_to(BACKEND_ROOT)}")
    else:
        if README_PATH.exists():
            backup = README_PATH.with_name(README_PATH.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
            shutil.copy2(README_PATH, backup)
            print(f"BACKUP: {backup.relative_to(BACKEND_ROOT)}")
        README_PATH.write_text(readme, encoding="utf-8")
        print(f"CREATED: {README_PATH.relative_to(BACKEND_ROOT)}")

    print("\nMultimodal V2 preparation files are ready.")
    print(f"Inherited symptom features: {len(symptoms)}")
    print(f"Legacy context/history features excluded pending review: {len(excluded_context)}")
    print(f"Legacy disease labels added to mapping worksheet for review: {len(disease_rows)}")
    print("Training template rows: 0 (intentionally empty; no patient data was fabricated).")
    print("Active production model: unchanged.")


def validate_csv(path: Path) -> int:
    symptoms, _ = read_legacy_symptoms()
    symptom_columns = [item["dataset_column"] for item in symptoms]
    expected_columns = METADATA_COLUMNS + DEMOGRAPHIC_COLUMNS + TEXT_COLUMNS + VITAL_COLUMNS + HISTORY_COLUMNS + LABEL_COLUMNS + symptom_columns
    if not path.exists():
        print(f"ERROR: File not found: {path}")
        return 2

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        actual_columns = reader.fieldnames or []
        missing_columns = [column for column in expected_columns if column not in actual_columns]
        if missing_columns:
            print("ERROR: Missing required schema columns:")
            for column in missing_columns:
                print(" -", column)
            return 2
        rows = list(reader)

    if not rows:
        print("ERROR: Dataset contains zero records. The template is intentionally empty and cannot train a model.")
        return 2

    errors: list[str] = []
    warnings: list[str] = []
    seen_sample_ids: set[str] = set()
    dataset_counts: Counter[str] = Counter()
    label_source_counts: Counter[str] = Counter()
    canonical_label_counts: Counter[str] = Counter()
    eligible_count = 0
    allowed_label_sources = {"clinician_confirmed", "adjudicated_research", "coded_discharge_proxy", "source_dataset_label"}
    allowed_label_statuses = {"approved_for_research", "needs_review", "excluded"}
    numeric_columns = ["age_years"] + VITAL_COLUMNS

    for line_number, row in enumerate(rows, start=2):
        sample_id = (row.get("sample_id") or "").strip()
        if not sample_id:
            errors.append(f"row {line_number}: sample_id is empty")
        elif sample_id in seen_sample_ids:
            errors.append(f"row {line_number}: duplicate sample_id {sample_id!r}")
        seen_sample_ids.add(sample_id)

        for col in ["patient_group_id", "dataset_source", "dataset_version", "source_encounter_id", "index_time"]:
            if not (row.get(col) or "").strip():
                errors.append(f"row {line_number}: required metadata field {col} is empty")

        for col in ["canonical_disease_id", "canonical_disease_name", "source_diagnosis_code", "source_diagnosis_code_system", "label_source", "label_status"]:
            if not (row.get(col) or "").strip():
                errors.append(f"row {line_number}: label field {col} is empty")

        label_source = (row.get("label_source") or "").strip()
        label_status = (row.get("label_status") or "").strip()
        if label_source and label_source not in allowed_label_sources:
            errors.append(f"row {line_number}: unsupported label_source {label_source!r}")
        if label_status and label_status not in allowed_label_statuses:
            errors.append(f"row {line_number}: unsupported label_status {label_status!r}")
        if label_source:
            label_source_counts[label_source] += 1
        if (row.get("canonical_disease_id") or "").strip():
            canonical_label_counts[row["canonical_disease_id"].strip()] += 1
        if (row.get("dataset_source") or "").strip():
            dataset_counts[row["dataset_source"].strip()] += 1
        if label_status == "approved_for_research":
            eligible_count += 1

        for col in symptom_columns:
            value = (row.get(col) or "").strip()
            if value not in {"", "0", "1"}:
                errors.append(f"row {line_number}: symptom {col} must be 0, 1, or blank; got {value!r}")

        for col in numeric_columns:
            value = (row.get(col) or "").strip()
            if value:
                try:
                    number = float(value)
                    if not (number == number and abs(number) != float("inf")):
                        raise ValueError
                except ValueError:
                    errors.append(f"row {line_number}: {col} is not a finite numeric value: {value!r}")

        history = (row.get("medical_history_codes_json") or "").strip()
        if history:
            try:
                parsed = json.loads(history)
                if not isinstance(parsed, list):
                    raise ValueError("must be a JSON array")
                for item in parsed:
                    if not isinstance(item, dict) or not item.get("code_system") or not item.get("code"):
                        raise ValueError("each history item must contain code_system and code")
            except (json.JSONDecodeError, ValueError) as exc:
                errors.append(f"row {line_number}: invalid medical_history_codes_json ({exc})")

        if label_source == "coded_discharge_proxy" and label_status == "approved_for_research":
            warnings.append(f"row {line_number}: coded discharge proxy label is approved for research; report it separately from clinician-confirmed labels")

    print(f"Rows inspected: {len(rows)}")
    print(f"Unique sample IDs: {len(seen_sample_ids)}")
    print(f"Distinct canonical disease labels: {len(canonical_label_counts)}")
    print(f"Rows marked approved_for_research: {eligible_count}")
    print("Rows by dataset source:", dict(dataset_counts))
    print("Rows by label source:", dict(label_source_counts))
    print("\nValidation errors:", len(errors))
    for message in errors[:100]:
        print("ERROR:", message)
    if len(errors) > 100:
        print(f"... {len(errors) - 100} additional errors not shown")
    print("Warnings:", len(warnings))
    for message in warnings[:50]:
        print("WARNING:", message)
    if len(warnings) > 50:
        print(f"... {len(warnings) - 50} additional warnings not shown")

    if errors:
        print("\nRESULT: FAIL. Fix schema/data-quality issues before training.")
        return 1
    print("\nRESULT: PASS for structural checks only. This is not clinical validation or approval to train/deploy.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare or structurally validate IntelliTriage Multimodal V2 data files.")
    parser.add_argument("--force", action="store_true", help="Back up and regenerate files created by this tool. Existing files are preserved by default.")
    parser.add_argument("--validate", type=Path, help="Validate a populated V2 CSV against the generated contract.")
    args = parser.parse_args()

    try:
        if args.validate:
            return validate_csv(args.validate if args.validate.is_absolute() else (Path.cwd() / args.validate).resolve())
        create_files(force=args.force)
        return 0
    except Exception as exc:  # provide actionable CLI errors rather than a raw traceback
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
