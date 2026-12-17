# Multimodal V2 Phase 2 review protocol

## Scope and safety

This review pack is built from the existing importer staging files. It does not create clinical mappings, convert temperature automatically, train a model, or change the active model. Keep the original staging CSVs unchanged.

## Decisions used by the current V2 multiclass contract

1. **Temperature:** the MIMIC-IV-ED triage documentation describes temperature in degrees Fahrenheit and warns that some values may be incorrectly documented as Celsius. The review sheet leaves `approved_source_unit` blank for every row. A reviewer must establish the unit from permitted source evidence; only explicit `F` or `C` approvals are converted. Formula: `C = (F - 32) * 5 / 9`; already-Celsius values are retained. Unresolved values must be marked excluded and stay blank.
2. **Chief complaint:** map an exact phrase to one or more approved canonical symptom keys only when the phrase explicitly supports those symptoms. The model input uses presence-only extraction: mapped features become `1`; every unmentioned feature remains blank/unknown, never `0`.
3. **Inherited symptoms:** all 126 inherited definitions and normalized keys require review. Populate `reviewed_definition`, `approved_canonical_symptom_key`, `clinical_review_basis`, reviewer, and date before approving. A column name or old normalized key is not itself a reviewed clinical definition.
4. **ICD mapping:** map using the pair `(source_code_system, source_code)`. ICD-9-CM and ICD-10-CM are distinct namespaces. Keep leading zeros and code strings intact. Each code must be approved for research or explicitly excluded.
5. **Multiple diagnoses:** the current candidate is a multiclass, one-target-per-encounter pipeline. Select exactly one `primary_target` per included encounter after review. Set other codes to `secondary_only` or `exclude`. The importer’s `seq_num=1` flag is an informational hint only, never an automatic primary selection. If no defensible primary target exists, mark all codes `exclude`; that encounter will not enter the single-target dataset. The original long-format diagnosis table preserves all codes.
6. **Label provenance:** MIMIC ED diagnoses are billed after ED discharge. The final target remains `coded_discharge_proxy`, even when mapped and approved for research. It is not a clinician-confirmed diagnosis. Evaluate proxy-label results separately from clinician-confirmed labels.

## Complete these review CSVs

- `temperature_unit_review.csv`: set approved source unit to `F` or `C`, add evidence reference, review status `approved` or `excluded`, reviewer and date.
- `chief_complaint_symptom_review.csv`: set `canonical_symptom_keys_json` to a JSON array of approved keys (for example `[]` only when reviewed as no mappable symptom); use status `approved`, `no_mappable_symptom`, or `excluded`; add rationale, reviewer and date.
- `inherited_symptom_feature_review.csv`: review all 126 rows; set a meaningful reviewed definition, approved canonical key, status `approved`, basis, reviewer and date.
- `icd_disease_code_mapping_review.csv`: set canonical ID/name for mapped codes and status `approved_for_research`; use `excluded` for codes that must not be targets; record the authoritative codebook/terminology reference and reviewer/date.
- `diagnosis_encounter_target_review.csv`: for every code row choose `primary_target`, `secondary_only`, or `exclude`; add rationale, reviewer and date. Exactly one primary is required per included encounter.

Dates should be ISO 8601 (`YYYY-MM-DD`). JSON arrays must use double quotes. Do not edit source staging data to make reviews pass.

## Run commands (from `src/backend`)

```powershell
python ml\complete_multimodal_v2_phase2.py --build-review-pack
# Complete the review CSVs in ml/data/multimodal_v2/phase2_review/
python ml\complete_multimodal_v2_phase2.py --finalize
python ml\prepare_multimodal_v2.py --validate ml\data\multimodal_v2\multimodal_v2_training.csv
```

`--finalize` also invokes the validator and writes an audit. A structural PASS means the CSV meets the contract; it does not mean clinical validation, generalisability, regulatory approval, or permission for clinical deployment.
