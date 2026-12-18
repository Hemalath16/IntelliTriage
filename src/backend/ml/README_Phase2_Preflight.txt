INTELLITRIAGE MULTIMODAL V2 - PHASE 2 PREFLIGHT HELPER

Purpose
-------
This read-only helper checks all five Phase 2 review CSVs and reports unresolved
statuses, missing reviewer metadata, invalid field combinations, key mismatches,
and encounter target-selection problems in one run. It does not approve or exclude
any clinical row, edit the review CSVs, finalize a training dataset, or train a model.

Install (run from src/backend in PowerShell)
--------------------------------------------
1. Download IntelliTriage_Phase2_Review_Preflight.zip.
2. Extract the ZIP into the backend ml folder:

   Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\IntelliTriage_Phase2_Review_Preflight.zip" -DestinationPath ".\ml" -Force

3. Compile and run:

   python -m py_compile .\ml\audit_multimodal_v2_phase2_preflight.py
   python .\ml\audit_multimodal_v2_phase2_preflight.py

Outputs
-------
ml/reports/multimodal_v2/phase2_review_preflight.json
ml/reports/multimodal_v2/phase2_review_issues.csv

Exit code 0 means the review sheets pass this structural preflight. Exit code 1
means review decisions or required metadata are still outstanding. Exit code 2
means the preflight could not start because a required source file/schema is missing
or invalid.

Important
---------
The helper is deliberately read-only for all source and review CSVs. A qualified
reviewer must make clinical symptom decisions, code mappings, temperature decisions,
and encounter target selections. Never use dummy reviewer names, invented dates,
or automatic approvals just to pass the checks.
