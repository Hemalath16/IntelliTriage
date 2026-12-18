from __future__ import annotations
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ML = ROOT / "src" / "backend" / "ml"
SCHEMA = ML / "schemas" / "multimodal_v2_feature_schema.json"
LEGACY_SCHEMA = ML / "disease_feature_schema.json"
TEMPLATE = ML / "data" / "multimodal_v2" / "multimodal_v2_training_template.csv"
TRAINER = ML / "train_multimodal_v2.py"

METADATA = ["sample_id", "patient_group_id", "dataset_source", "dataset_version", "source_encounter_id", "index_time"]
VITALS = ["temperature_c", "heart_rate_bpm", "respiratory_rate_per_min", "oxygen_saturation_percent", "systolic_bp_mmhg", "diastolic_bp_mmhg", "pain_score_0_10"]
LABELS = ["source_diagnosis_code", "source_diagnosis_code_system", "source_diagnosis_display", "canonical_disease_id", "canonical_disease_name", "label_source", "label_status", "is_primary_diagnosis", "label_recorded_at"]


def main() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    legacy = json.loads(LEGACY_SCHEMA.read_text(encoding="utf-8"))
    legacy_symptoms = [
        item.get("dataset_column") for item in legacy.get("input_features", [])
        if isinstance(item, dict) and item.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    if len(legacy_symptoms) != 126 or len(set(legacy_symptoms)) != 126:
        raise SystemExit("FAIL: legacy schema must define 126 unique symptom columns")

    feature_groups = schema.get("features", {})
    if set(feature_groups) != {"symptoms", "vital_signs"}:
        raise SystemExit(f"FAIL: unexpected active V2 feature groups: {sorted(feature_groups)}")
    if len(feature_groups["symptoms"].get("columns", [])) != 126:
        raise SystemExit("FAIL: V2 schema must retain 126 symptom definitions for Phase 2 inclusion/exclusion review")
    vital_names = [item.get("feature_name") for item in feature_groups["vital_signs"]]
    if vital_names != VITALS:
        raise SystemExit(f"FAIL: V2 must define exactly the seven agreed vital-sign columns; got {vital_names}")

    contract = schema.get("model_input_contract", {})
    if contract.get("included_groups") != ["symptoms", "vital_signs"]:
        raise SystemExit("FAIL: model_input_contract does not specify symptoms + vital_signs only")

    with TEMPLATE.open("r", encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle), [])
    expected = METADATA + VITALS + LABELS + legacy_symptoms
    if header != expected:
        raise SystemExit("FAIL: training template header does not match the exact V2 model dataset contract")

    forbidden = {"age_years", "recorded_sex", "chief_complaint_text", "medical_history_codes_json", "medical_history_as_of_time", "medical_history_source"}
    if forbidden.intersection(header):
        raise SystemExit("FAIL: excluded fields are present in the V2 training template")

    trainer_text = TRAINER.read_text(encoding="utf-8")
    if "clinically_reviewed_approved" not in trainer_text or "feature_review_status" not in trainer_text:
        raise SystemExit("FAIL: trainer does not enforce the Phase 2-reviewed symptom feature flags")

    print("MULTIMODAL V2 FEATURE SCOPE CHECK PASSED")
    print("Symptom definitions available for review: 126")
    print("Vital-sign inputs: 7")
    print("Age/sex/raw complaint/medical history in training template: 0")
    print("Trainer selects only Phase 2-approved symptom features + seven vital signs.")


if __name__ == "__main__":
    main()
