# IntelliTriage ML completion package

This package keeps the live symptom-only model unchanged and adds a safe, offline route for learning from future doctor feedback. It also adds a read-only Phase 2/3 readiness audit and a guarded V2 runner.

## What this package does

1. `audit_multimodal_v2_readiness.py` reports review-sheet progress without changing or approving clinical records.
2. `run_multimodal_v2_phase2_phase3.ps1` calls the existing Phase 2 finalizer and full V2 trainer. It stops if review sheets are unresolved or the dataset does not support training.
3. `export_doctor_feedback_training_data_v2.py` exports only exact prediction-snapshot feedback and adds a keyed pseudonymous patient group ID for grouped evaluation.
4. `train_doctor_feedback_candidate.py` maps reviewed doctor-confirmed diagnoses to canonical disease IDs, compares separate candidate estimators with patient-grouped CV and calibration diagnostics, and writes a candidate artifact only. It never replaces the live model.
5. `run_feedback_learning.ps1` runs the feedback export and candidate gate in sequence.

## Important status interpretation

- Disease prediction does not require doctor feedback. The active SymbiPredict model can generate predictions before a doctor has completed a feedback form.
- Zero rows in the doctor-feedback export means no eligible doctor feedback has been collected. It is not evidence that the disease-prediction model itself returned zero predictions.
- With no registered/approved doctors, no working mapping/assignment flow and no completed doctor reviews, zero feedback rows are expected.
- Do not describe the model as already trained from doctor feedback. The accurate description is: **feedback-enabled offline learning pipeline; candidate training awaits reviewed clinician feedback**.
- The full MIMIC V2 dataset remains blocked until the five review sheets are completed with evidence and reviewer details. This package deliberately does not auto-approve any of the 1,333 review decisions.

## One-time root `.env` additions

Keep the existing project root `.env`. The backend exporter requires:

```env
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_SERVICE_ROLE_KEY=YOUR_SERVER_ONLY_SECRET_KEY
INTELLITRIAGE_FEEDBACK_GROUP_SALT=GENERATE_A_PRIVATE_RANDOM_VALUE_AT_LEAST_32_CHARACTERS
```

Keep `SUPABASE_SERVICE_ROLE_KEY` out of all `VITE_` variables and never commit or share it. The HMAC salt must remain stable between exports so the same patient receives the same pseudonymous group ID. Do not change the salt after collecting records unless intentionally starting a new research grouping domain.

## Install into the local project

Extract the ZIP into a temporary folder. Copy the package's `src\backend\ml\` files into:

`C:\Users\hemal\IntelliTriage\src\backend\ml\`

Do not overwrite existing files with the same name; these are new files. Back up the project before copying.

## Verify the existing symptom-only model first

This smoke test does not need doctor feedback or doctor mapping. It loads the trained artifact and confirms that the service can return three ranked candidates using feature names from the model schema. It is a software check only, not clinical validation.

```powershell
cd C:\Users\hemal\IntelliTriage\src\backend
python .\ml\test_sparse_symptom_model_smoke.py
```

## Run the Phase 2/3 readiness check

```powershell
cd C:\Users\hemal\IntelliTriage\src\backend
python .\ml\audit_multimodal_v2_readiness.py
```

To attempt strict finalization and full V2 training after clinical review is complete:

```powershell
.\ml\run_multimodal_v2_phase2_phase3.ps1
```

The current repository review pack reports 196 temperature decisions, 179 complaint mappings, 126 inherited features, 288 ICD mappings and 544 encounter-role decisions still requiring review. The finalizer is designed to stop until those decisions are completed and signed by reviewers.

## Run future feedback learning

Only after doctors are registered, mapping/assignment is working, and real doctor feedback has been saved:

```powershell
.\ml\run_feedback_learning.ps1
```

The first export may legitimately have zero rows. When records exist, the exporter creates a diagnosis mapping review CSV under `ml\data\feedback_learning\`. A reviewer must map each confirmed diagnosis to a canonical disease ID with a source reference and reviewer identity, using `review_status=approved_for_research`, before the candidate trainer can use it.

Candidate artifacts are written only to `ml\models\feedback_candidate\`. They are never loaded by the live prediction API and are not automatically deployed.

## Tests

```powershell
python -m py_compile .\ml\audit_multimodal_v2_readiness.py .\ml\test_sparse_symptom_model_smoke.py .\ml\export_doctor_feedback_training_data_v2.py .\ml\train_doctor_feedback_candidate.py
```

For the full V2 pipeline, use the existing `ml\requirements-phase3.txt` dependencies. For feedback export, the environment also needs `python-dotenv` and `supabase`, already installed in the project previously.
