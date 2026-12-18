from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "src" / "backend"
ML = BACKEND / "ml"

PREPARE = ML / "prepare_multimodal_v2.py"
TRAIN = ML / "train_multimodal_v2.py"
FINALIZER = ML / "complete_multimodal_v2_phase2.py"
SCHEMA = ML / "schemas" / "multimodal_v2_feature_schema.json"
TEMPLATE = ML / "data" / "multimodal_v2" / "multimodal_v2_training_template.csv"
LEGACY_SCHEMA = ML / "disease_feature_schema.json"

VITAL_COLUMNS = [
    "temperature_c",
    "heart_rate_bpm",
    "respiratory_rate_per_min",
    "oxygen_saturation_percent",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "pain_score_0_10",
]
METADATA_COLUMNS = [
    "sample_id", "patient_group_id", "dataset_source",
    "dataset_version", "source_encounter_id", "index_time",
]
LABEL_COLUMNS = [
    "source_diagnosis_code", "source_diagnosis_code_system",
    "source_diagnosis_display", "canonical_disease_id",
    "canonical_disease_name", "label_source", "label_status",
    "is_primary_diagnosis", "label_recorded_at",
]


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"Could not safely patch {label}: expected one matching block, found {count}. "
            "No project files have been changed."
        )
    return source.replace(old, new, 1)


def main() -> None:
    required = [PREPARE, TRAIN, FINALIZER, SCHEMA, LEGACY_SCHEMA, TEMPLATE]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required project files are missing:\n" + "\n".join(missing))

    prepare = PREPARE.read_text(encoding="utf-8")
    train = TRAIN.read_text(encoding="utf-8")
    finalizer = FINALIZER.read_text(encoding="utf-8")

    # 1) Make the training template and structural validator contain only
    # metadata, target/provenance, 7 vitals, and the 126 symptom columns.
    prepare = replace_once(
        prepare,
        'DEMOGRAPHIC_COLUMNS = ["age_years", "recorded_sex"]\nTEXT_COLUMNS = ["chief_complaint_text"]\n',
        "",
        "remove demographic/text training columns",
    )
    prepare = replace_once(
        prepare,
        'HISTORY_COLUMNS = ["medical_history_codes_json", "medical_history_as_of_time", "medical_history_source"]\n',
        "",
        "remove medical-history training columns",
    )
    prepare = replace_once(
        prepare,
        '            "A separate data contract for research candidate training using symptoms, "\n            "prediction-time vital signs, and documented pre-index medical history."\n',
        '            "Research-only candidate training using reviewed symptom indicators and seven "\n'
        '            "prediction-time vital-sign features. Age, sex, raw complaint text, and medical "\n'
        '            "history are excluded from this V2 training contract."\n',
        "V2 schema purpose",
    )
    prepare = replace_once(
        prepare,
        '            "demographics": [\n'
        '                {"feature_name": "age_years", "data_type": "numeric_nullable", "unit": "years", "default_model_input": "candidate_subject_to_fairness_review"},\n'
        '                {"feature_name": "recorded_sex", "data_type": "categorical_nullable", "default_model_input": "candidate_subject_to_fairness_review"},\n'
        '            ],\n'
        '            "chief_complaint": [\n'
        '                {"feature_name": "chief_complaint_text", "data_type": "text_nullable", "default_model_input": False,\n'
        '                 "requirements": ["Remove/retain no direct identifiers", "Review source-specific de-identification", "Add reviewed phrase-to-symptom mappings before use"]}\n'
        '            ],\n',
        "",
        "remove demographics and complaint text from model schema",
    )
    prepare = replace_once(
        prepare,
        '                {"feature_name": "pain_score_0_10", "data_type": "numeric_nullable", "unit": "0-10 scale", "default_model_input": "only_after_source_scale_validation"},\n',
        '                {"feature_name": "pain_score_0_10", "data_type": "numeric_nullable", "unit": "0-10 scale", "default_model_input": True, "validation_rule": "0 to 10 inclusive when present"},\n',
        "V2 pain score schema validation rule",
    )
    prepare = replace_once(
        prepare,
        '            "medical_history": [\n'
        '                {"feature_name": "medical_history_codes_json", "data_type": "json_array_string_nullable",\n'
        '                 "item_shape": {"code_system": "string", "code": "string"},\n'
        '                 "default_model_input": "only_after_code_mapping_and_clinical_privacy_review",\n'
        '                 "temporal_rule": "Include only conditions documented before or at index_time."},\n'
        '                {"feature_name": "medical_history_as_of_time", "data_type": "datetime_nullable", "default_model_input": False},\n'
        '                {"feature_name": "medical_history_source", "data_type": "string_nullable", "default_model_input": False},\n'
        '            ],\n',
        "",
        "remove medical history from model schema",
    )
    prepare = replace_once(
        prepare,
        '            "Never synthesize patient records, symptoms, vital signs, history, or diagnosis labels to increase dataset size.",\n',
        '            "Never synthesize patient records, symptoms, vital signs, or diagnosis labels to increase dataset size.",\n',
        "remove history from active V2 data rule",
    )
    prepare = replace_once(
        prepare,
        '            "Do not include sensitive history fields unless necessity, permissions, and clinical/privacy review are documented.",\n',
        "",
        "remove future history feature instruction from current V2 schema",
    )
    prepare = replace_once(
        prepare,
        '    training_columns = (\n'
        '        METADATA_COLUMNS + DEMOGRAPHIC_COLUMNS + TEXT_COLUMNS + VITAL_COLUMNS\n'
        '        + HISTORY_COLUMNS + LABEL_COLUMNS + [item["dataset_column"] for item in symptoms]\n'
        '    )\n',
        '    training_columns = (\n'
        '        METADATA_COLUMNS + VITAL_COLUMNS + LABEL_COLUMNS\n'
        '        + [item["dataset_column"] for item in symptoms]\n'
        '    )\n',
        "training template feature contract",
    )
    prepare = replace_once(
        prepare,
        '    print(f"Legacy context/history features excluded pending review: {len(excluded_context)}")\n',
        '    print(f"Legacy context features excluded from this V2 model: {len(excluded_context)}")\n',
        "preparation summary",
    )
    prepare = replace_once(
        prepare,
        '    expected_columns = METADATA_COLUMNS + DEMOGRAPHIC_COLUMNS + TEXT_COLUMNS + VITAL_COLUMNS + HISTORY_COLUMNS + LABEL_COLUMNS + symptom_columns\n',
        '    expected_columns = METADATA_COLUMNS + VITAL_COLUMNS + LABEL_COLUMNS + symptom_columns\n',
        "structural validator columns",
    )
    prepare = replace_once(
        prepare,
        '    numeric_columns = ["age_years"] + VITAL_COLUMNS\n',
        '    numeric_columns = VITAL_COLUMNS\n',
        "structural validator numeric columns",
    )
    history_validation = (
        '        history = (row.get("medical_history_codes_json") or "").strip()\n'
        '        if history:\n'
        '            try:\n'
        '                parsed = json.loads(history)\n'
        '                if not isinstance(parsed, list):\n'
        '                    raise ValueError("must be a JSON array")\n'
        '                for item in parsed:\n'
        '                    if not isinstance(item, dict) or not item.get("code_system") or not item.get("code"):\n'
        '                        raise ValueError("each history item must contain code_system and code")\n'
        '            except (json.JSONDecodeError, ValueError) as exc:\n'
        '                errors.append(f"row {line_number}: invalid medical_history_codes_json ({exc})")\n'
        '\n'
    )
    prepare = replace_once(prepare, history_validation, "", "medical history validator block")
    prepare = replace_once(
        prepare,
        '                except ValueError:\n'
        '                    errors.append(f"row {line_number}: {col} is not a finite numeric value: {value!r}")\n'
        '\n'
        '        if label_source == "coded_discharge_proxy" and label_status == "approved_for_research":\n',
        '                except ValueError:\n'
        '                    errors.append(f"row {line_number}: {col} is not a finite numeric value: {value!r}")\n'
        '                    continue\n'
        '                if col == "pain_score_0_10" and not 0.0 <= number <= 10.0:\n'
        '                    errors.append(f"row {line_number}: pain_score_0_10 must be between 0 and 10; got {value!r}")\n'
        '\n'
        '        if label_source == "coded_discharge_proxy" and label_status == "approved_for_research":\n',
        "pain score range validation",
    )
    # The README is embedded as a one-line f-string containing literal \\n escapes.
    # Match those escaped sequences, not physical newline characters.
    prepare = replace_once(
        prepare,
        'This is a separate research-only data contract. It does not alter or replace the current sparse symptom model.\\n\\n## Files created',
        'This is a separate research-only data contract. It does not alter or replace the current sparse symptom model.\\n\\n## Current model inputs\\n\\nThe V2 candidate uses only reviewed symptom indicators from the 126 inherited definitions (only the explicitly approved subset after Phase 2 review) and seven vital signs: temperature, heart rate, respiratory rate, oxygen saturation, systolic blood pressure, diastolic blood pressure, and pain score. Age, sex, raw chief-complaint text, and medical history are excluded from the final V2 training dataset. Reviewed chief-complaint phrases may be used during preprocessing to create symptom indicators; raw complaint text is not a model feature.\\n\\n## Files created',
        "V2 preparation README scope",
    )
    prepare = replace_once(
        prepare,
        '- Medical history: `medical_history_codes_json` is a JSON array of `{{"code_system":"...","code":"..."}}` objects. Include only history documented before or at `index_time`.\\n',
        "",
        "remove medical history README instructions",
    )

    # 2) Make trainer use only Phase-2-approved symptom columns from the V2
    # schema. The legacy schema is used only to validate the 126-name contract.
    train = replace_once(
        train,
        'LEGACY_SCHEMA = ML_ROOT / "disease_feature_schema.json"\n',
        'LEGACY_SCHEMA = ML_ROOT / "disease_feature_schema.json"\nV2_SCHEMA = ML_ROOT / "schemas" / "multimodal_v2_feature_schema.json"\n',
        "V2 schema path",
    )
    old_reader = (
        'def read_symptom_columns() -> list[str]:\n'
        '    if not LEGACY_SCHEMA.exists():\n'
        '        raise FileNotFoundError(f"Legacy feature schema is missing: {LEGACY_SCHEMA}")\n'
        '    schema = json.loads(LEGACY_SCHEMA.read_text(encoding="utf-8"))\n'
        '    features = [\n'
        '        item.get("dataset_column")\n'
        '        for item in schema.get("input_features", [])\n'
        '        if isinstance(item, dict)\n'
        '        and item.get("input_source") == "visit_symptoms_or_clinical_observations"\n'
        '    ]\n'
        '    if len(features) != 126 or any(not x for x in features) or len(set(features)) != 126:\n'
        '        raise ValueError(\n'
        '            "Expected exactly 126 unique inherited symptom columns in disease_feature_schema.json; "\n'
        '            f"found {len(features)}. Resolve the Phase 2 schema contract before training."\n'
        '        )\n'
        '    return features\n'
    )
    new_reader = (
        'def read_symptom_columns() -> list[str]:\n'
        '    """Return only symptom columns explicitly approved in the Phase 2 V2 review."""\n'
        '    if not LEGACY_SCHEMA.exists():\n'
        '        raise FileNotFoundError(f"Legacy feature schema is missing: {LEGACY_SCHEMA}")\n'
        '    if not V2_SCHEMA.exists():\n'
        '        raise FileNotFoundError(f"Reviewed V2 feature schema is missing: {V2_SCHEMA}")\n'
        '\n'
        '    legacy = json.loads(LEGACY_SCHEMA.read_text(encoding="utf-8"))\n'
        '    legacy_features = [\n'
        '        item.get("dataset_column")\n'
        '        for item in legacy.get("input_features", [])\n'
        '        if isinstance(item, dict)\n'
        '        and item.get("input_source") == "visit_symptoms_or_clinical_observations"\n'
        '    ]\n'
        '    if len(legacy_features) != 126 or any(not x for x in legacy_features) or len(set(legacy_features)) != 126:\n'
        '        raise ValueError("The inherited baseline schema must define exactly 126 unique symptom columns.")\n'
        '\n'
        '    v2 = json.loads(V2_SCHEMA.read_text(encoding="utf-8"))\n'
        '    symptom_spec = v2.get("features", {}).get("symptoms", {})\n'
        '    if symptom_spec.get("feature_review_status") != "reviewed_with_explicit_inclusions_and_exclusions":\n'
        '        raise ValueError("Phase 2 symptom review is not finalized. Run complete_multimodal_v2_phase2.py --finalize before training.")\n'
        '    definitions = symptom_spec.get("columns", [])\n'
        '    if len(definitions) != 126:\n'
        '        raise ValueError(f"V2 schema must retain all 126 symptom definitions; found {len(definitions)}.")\n'
        '    schema_names = {item.get("feature_name") for item in definitions if isinstance(item, dict)}\n'
        '    if schema_names != set(legacy_features):\n'
        '        raise ValueError("V2 symptom definitions do not match the 126 inherited symptom columns.")\n'
        '\n'
        '    features = [\n'
        '        item.get("feature_name")\n'
        '        for item in definitions\n'
        '        if isinstance(item, dict)\n'
        '        and item.get("default_model_input") is True\n'
        '        and item.get("source_mapping_status") == "clinically_reviewed_approved"\n'
        '    ]\n'
        '    if not features or len(features) != len(set(features)):\n'
        '        raise ValueError("No unique Phase 2-approved symptom features are enabled for V2 training.")\n'
        '    declared_active = symptom_spec.get("active_feature_count")\n'
        '    if declared_active is not None and declared_active != len(features):\n'
        '        raise ValueError("V2 active_feature_count does not match the explicitly approved symptom features.")\n'
        '    return features\n'
    )
    train = replace_once(train, old_reader, new_reader, "Phase 2-approved symptom reader")
    train = replace_once(
        train,
        '        converted = pd.to_numeric(original, errors="coerce")\n'
        '        bad = original.notna() & converted.isna()\n'
        '        if bad.any():\n'
        '            errors.append(f"Vital feature {col!r} contains nonnumeric values.")\n'
        '        finite = converted.dropna().map(math.isfinite)\n',
        '        converted = pd.to_numeric(original, errors="coerce")\n'
        '        bad = original.notna() & converted.isna()\n'
        '        if bad.any():\n'
        '            errors.append(f"Vital feature {col!r} contains nonnumeric values.")\n'
        '        if col == "pain_score_0_10":\n'
        '            outside_scale = converted.notna() & ~converted.between(0.0, 10.0)\n'
        '            if outside_scale.any():\n'
        '                errors.append("pain_score_0_10 must be within the documented 0-10 scale.")\n'
        '        finite = converted.dropna().map(math.isfinite)\n',
        "trainer pain scale validation",
    )
    train = replace_once(
        train,
        '        "excluded_feature_groups": {\n'
        '            "chief_complaint_text": "disabled pending separate de-identification/text review",\n'
        '            "age_years_and_recorded_sex": "disabled pending fairness review",\n'
        '            "medical_history_codes_json": "disabled pending separate history-code mapping and privacy review",\n'
        '        },\n',
        '        "excluded_feature_groups": {\n'
        '            "chief_complaint_text": "used only for reviewed symptom extraction during preprocessing; not retained as a model input",\n'
        '            "age_years_and_recorded_sex": "excluded from current V2 training scope",\n'
        '            "medical_history": "excluded from current V2 training scope",\n'
        '        },\n',
        "training report excluded feature groups",
    )
    train = replace_once(
        train,
        '            "Age, sex, raw chief-complaint text and medical-history codes are excluded pending their separate fairness, de-identification, mapping and privacy reviews.",\n',
        '            "Age, sex and medical history are excluded from the current V2 training scope. Raw chief-complaint text is used only to derive reviewed symptom indicators and is not a model input.",\n',
        "training report limitations",
    )

    # 3) Ensure finalizer documentation clearly distinguishes complaint text as
    # a preprocessing source, not a trained feature.
    finalizer = replace_once(
        finalizer,
        '        "symptom_encoding": "Reviewed explicit complaint mappings set feature=1 only; unmentioned features remain blank/unknown.",\n',
        '        "symptom_encoding": "Reviewed chief-complaint phrase mappings are used only during preprocessing to set approved symptom indicators to 1; raw complaint text is not included in the final training CSV; unmentioned features remain blank/unknown.",\n',
        "Phase 2 final audit symptom description",
    )
    finalizer = replace_once(
        finalizer,
        '    # Invoke the approved project validator. It checks schema, required fields, numeric/binary values and JSON history.\n',
        '    # Invoke the project validator. It checks the symptoms-plus-vitals contract, required labels, and numeric/binary values.\n',
        "Phase 2 finalizer validation comment",
    )

    # 4) Update the already-generated schema and empty template without
    # regenerating/overwriting any of the human-review CSVs or source mappings.
    schema_obj = json.loads(SCHEMA.read_text(encoding="utf-8"))
    feature_groups = schema_obj.setdefault("features", {})
    for key in ("demographics", "chief_complaint", "medical_history"):
        feature_groups.pop(key, None)

    if "symptoms" not in feature_groups or "vital_signs" not in feature_groups:
        raise RuntimeError("Existing V2 schema is missing symptoms or vital_signs; no files have been written.")

    schema_obj["purpose"] = (
        "Research-only V2 candidate training using Phase 2-reviewed symptom indicators "
        "and seven prediction-time vital-sign features only. Age, sex, raw complaint text, "
        "and medical history are excluded from the current training contract."
    )
    schema_obj["model_input_contract"] = {
        "included_groups": ["symptoms", "vital_signs"],
        "vital_feature_count": 7,
        "symptom_definition_count": 126,
        "symptom_activation_rule": (
            "Only features explicitly marked default_model_input=true and "
            "source_mapping_status=clinically_reviewed_approved after Phase 2 review are used."
        ),
        "chief_complaint_text": (
            "Preprocessing source only: reviewed explicit phrases are converted to symptom indicators. "
            "Raw complaint text is not retained in the final training dataset and is not a model feature."
        ),
        "excluded": ["age_years", "recorded_sex", "medical_history"],
    }
    for item in feature_groups["vital_signs"]:
        if item.get("feature_name") == "pain_score_0_10":
            item["default_model_input"] = True
            item["validation_rule"] = "If present, numeric value must be within 0 to 10 inclusive."

    # The training template is expected to be empty; never silently discard populated rows.
    with TEMPLATE.open("r", encoding="utf-8-sig", newline="") as handle:
        existing_rows = list(csv.reader(handle))
    if len(existing_rows) > 1 and any(any(cell.strip() for cell in row) for row in existing_rows[1:]):
        raise RuntimeError(
            "Training template contains data rows. Installer will not overwrite it; "
            "move/review the data manually before applying this scope patch."
        )

    legacy = json.loads(LEGACY_SCHEMA.read_text(encoding="utf-8"))
    symptoms = [
        item.get("dataset_column")
        for item in legacy.get("input_features", [])
        if isinstance(item, dict)
        and item.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    if len(symptoms) != 126 or any(not item for item in symptoms) or len(set(symptoms)) != 126:
        raise RuntimeError("Legacy schema does not contain exactly 126 unique symptom features.")

    template_columns = METADATA_COLUMNS + VITAL_COLUMNS + LABEL_COLUMNS + symptoms

    # 5) Prepare all edits in memory first, then make timestamped backups and write.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_root = ROOT / ".intellitriage_backups" / f"multimodal_scope_{timestamp}"
    targets = [PREPARE, TRAIN, FINALIZER, SCHEMA, TEMPLATE]
    for target in targets:
        relative = target.relative_to(ROOT)
        backup_path = backup_root / relative
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup_path)

    PREPARE.write_text(prepare, encoding="utf-8")
    TRAIN.write_text(train, encoding="utf-8")
    FINALIZER.write_text(finalizer, encoding="utf-8")
    SCHEMA.write_text(json.dumps(schema_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with TEMPLATE.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(template_columns)

    print("MULTIMODAL V2 SCOPE PATCH APPLIED")
    print("Model inputs: Phase 2-approved symptom features + 7 vital signs")
    print("Excluded from current training dataset: age, sex, raw complaint text, medical history")
    print("Chief complaint remains a reviewed preprocessing source for symptom indicators only.")
    print("Trainer now blocks until symptom feature review is finalized.")
    print("Pain score validation: 0-10 inclusive when present.")
    print(f"Template columns: {len(template_columns)}")
    print(f"Backups: {backup_root}")


if __name__ == "__main__":
    main()
