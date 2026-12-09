IntelliTriage - Backend + Adult IITT Integration Batch (corrected v2)

Why v2 exists
-------------
The previous installer stopped before writing any project files. It expected
both saved-record validation blocks in triage.py to have identical error text.
The repository's current main branch has two equivalent blocks with slightly
different wording. This v2 installer safely recognizes both variants.

What it changes
---------------
1. Adds assessment-scoped observation POST/GET and visit-level pregnancy PATCH
   routes to src/backend/routes/nurse.py.
2. Updates saved-record triage evaluation in routes/triage.py to require and
   filter by assessment_id, load visit-level pregnancy context, and pass only
   the current observation snapshot to Member 3's evaluator.
3. Adds NOT_ASSESSED to the accepted pregnancy status values in
   services/adult_iitt_input_service.py.
4. Creates a DB-row adapter, a focused integration test module, a Supabase SQL
   migration, and an API contract note.

Safety rules
------------
- The installer validates all transformations before writing project files.
- It creates .bak copies of modified files beside the originals.
- It refuses to overwrite any newly-created target file.
- It does not change triage_engine_service.py or adult_iitt_rules_service.py.
- It does not merge the divergent backend branch.
- It does not add UNIQUE(visit_id, observation_code).
- It leaves automated urgency classification disabled.
- It keeps the existing doctor feedback routes untouched.
- Nurse feedback remains future scope and is not part of this batch.

Apply
-----
1. Keep your existing branch: integration/initial-integration.
2. Extract this ZIP into the IntelliTriage repository root (the folder that
   contains .git), merging the intellitriage_backend_triage_batch_v2 folder.
3. From the repository root, run:

   python .\intellitriage_backend_triage_batch_v2\apply_backend_triage_integration.py

4. If it reports success, inspect git status and the .bak files.
5. Review the generated SQL migration at:

   src\backend\migrations\20261209_add_assessment_scoped_observations.sql

6. Apply that SQL in Supabase SQL Editor before using the new endpoints.
7. Verify from src\backend:

   python -m compileall -q .
   python -m pytest test_clinical_observation_contract_integration.py test_adult_iitt_input.py test_adult_iitt_rules.py test_triage_engine.py -q
   python -m pytest test_clinical_release_readiness_service.py -q
   git diff --check

If the script refuses to run
----------------------------
Do not force it or manually remove checks. Copy the complete error output.
The project files are not changed when a pre-write validation check fails.

Frontend dependency
-------------------
The frontend must create one UUID per assessment session and reuse it for
observation writes and both saved-record triage requests. A reassessment in
the same visit must use a new assessment UUID. This batch does not alter
frontend files.
