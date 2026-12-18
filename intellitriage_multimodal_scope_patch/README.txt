IntelliTriage Multimodal V2 Scope Patch

Purpose
- Locks current V2 model input to Phase 2-approved symptom features plus seven vital signs.
- Removes age, sex, raw complaint text, and medical history from the final V2 training CSV contract.
- Keeps chief-complaint text only in staging/preprocessing so reviewed complaint phrases can produce symptom indicators.
- Fixes trainer selection so symptom features excluded by Phase 2 review are not passed to the model.
- Validates pain score as numeric 0..10 when present.

Install
1. Extract this ZIP into the IntelliTriage repository root.
2. From the repository root, run:
   python .\intellitriage_multimodal_scope_patch\apply_multimodal_scope_patch.py

The installer creates timestamped backups under .intellitriage_backups.
It does not modify the review CSVs, MIMIC source staging data, live model, or GitHub.
It refuses to overwrite a populated training template.

Verify
From the repository root, run:
   python .\intellitriage_multimodal_scope_patch\verify_multimodal_v2_scope.py

Then from src/backend run:
   python -m py_compile .\ml\prepare_multimodal_v2.py .\ml\complete_multimodal_v2_phase2.py .\ml\train_multimodal_v2.py
   python .\ml\audit_multimodal_v2_readiness.py

Do not run the trainer until Phase 2 reviews are complete, the finalizer succeeds, and the readiness audit says the full V2 candidate is ready for training.
