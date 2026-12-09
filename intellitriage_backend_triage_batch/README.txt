IntelliTriage - Initial Backend + Triage Integration Batch

This is a patch installer, not a replacement repository.
It starts from your current main branch and preserves your existing Member 3
triage_engine_service.py and candidate/shadow evaluation logic.

Apply:
1. Extract this ZIP into the IntelliTriage repository root (folder containing .git).
2. Open PowerShell in that repository root.
3. Run: python .\apply_backend_triage_integration.py
4. Review the printed list of changed/created files.
5. Review the SQL migration in src\backend\migrations and apply it in Supabase.
6. Run the verification commands from src\backend (also documented in the new doc).

Safety:
- The installer makes .bak copies beside modified files.
- It refuses to overwrite files it intends to create.
- It checks expected code markers before writing and aborts if local code differs.
- It does not change frontend files.
- It does not merge the diverged backend branch.
- It does not enable automated clinical classification.
- It does not add a UNIQUE constraint to (visit_id, observation_code).

Frontend follow-up required:
The frontend must create one UUID per assessment session and reuse it for
all observation writes and the saved-record evaluation/save request. A new
reassessment in the same visit must use a new UUID.
