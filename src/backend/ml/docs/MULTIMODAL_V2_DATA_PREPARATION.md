# IntelliTriage Multimodal V2 – data preparation

This is a separate research-only data contract. It does not alter or replace the current sparse symptom model.

## Files created

- `ml/schemas/multimodal_v2_feature_schema.json`: canonical V2 feature and label contract.
- `ml/data/multimodal_v2/multimodal_v2_training_template.csv`: empty one-row-per-encounter template with 126 inherited symptom columns.
- `ml/data/multimodal_v2/disease_label_mapping_template.csv`: mapping template from source diagnosis codes/labels to canonical disease IDs.
- `ml/data/multimodal_v2/symptom_mapping_template.csv`: inherited symptom column mapping reference; these mappings still require review before cross-source use.
- `ml/sources/mimic_iv_ed_source_mapping.json`: proposed MIMIC-IV-ED source mapping and leakage exclusions.

## Run

From `src/backend` with the project virtual environment active:

```powershell
python ml\prepare_multimodal_v2.py
```

To check a populated CSV later:

```powershell
python ml\prepare_multimodal_v2.py --validate ml\data\multimodal_v2\your_prepared_dataset.csv
```

## Row structure

Each row represents one encounter at a defined prediction `index_time`. `patient_group_id` must be stable across all encounters for the same person so that all encounters from one person remain in a single validation split. Do not place direct identifiers in modelling exports.

- Symptom columns: `1` = explicitly present, `0` = explicitly absent, blank = unknown/not documented. Never convert unknown to absent.
- Vitals: convert to the units in the schema and use values available at or before `index_time` only.
- Medical history: `medical_history_codes_json` is a JSON array of `{"code_system":"...","code":"..."}` objects. Include only history documented before or at `index_time`.
- Target: `canonical_disease_id` must come from a reviewed mapping. Keep `label_source` and `label_status` populated.
- Candidate training rows must have `label_status=approved_for_research`; proxy discharge codes must remain separately identifiable and separately evaluated.

## MIMIC-IV-ED notes

MIMIC-IV-ED includes ED stay, triage, vital-sign, medication reconciliation and coded diagnosis data. Its triage table includes temperature, heart rate, respiratory rate, oxygen saturation, blood pressure, pain and chief complaint. The triage table has no timestamp; `edstays.intime` is the closest available proxy. Coded diagnoses are determined after ED discharge for billing and must be treated as proxy labels rather than automatically confirmed clinical diagnoses. Do not use acuity, disposition, post-index observations, medications or outcomes as disease-model input features.

The staging paths currently committed for this phase identify MIMIC-IV-ED Demo 2.2, an openly accessible 100-patient subset distributed under the Open Data Commons Open Database License v1.0 (ODbL-1.0). Retain the dataset citation and comply with the license. This is distinct from the full MIMIC-IV-ED 2.2 release, which requires credentialed PhysioNet access, human-subjects training, and a signed Data Use Agreement. Never place full restricted data in this public repository.

## Important safeguards

1. Do not create synthetic or invented patient rows to fill this template.
2. Do not automatically equate missing symptoms with absent symptoms.
3. Do not merge diagnosis labels across datasets by fuzzy text matching. Review source-code mappings and document ambiguity.
4. Do not mix proxy coded labels with clinician-confirmed labels without separate source-level evaluation.
5. Keep patient groups intact across splits; use a held-out patient-level test set and, where possible, external/local validation.
6. Do not use ML scores to determine RED/YELLOW/GREEN urgency. Clinical urgency remains a separate reviewed workflow.
7. Keep this candidate model separate from the live nurse-facing model until it passes independent validation and clinical review.
