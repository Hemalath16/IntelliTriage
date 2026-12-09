IntelliTriage - GET Visits + AVPU Integration Batch

Purpose
-------
This small patch adds the backend branch's GET /api/nurse/visits route and
AVPU vital-sign handling to the clean assessment-scoped observation code.
It does not replace nurse.py, triage.py, or either triage engine service.
It does not change clinical rules or enable automated classification.

Before applying
---------------
1. Switch to the recovery branch, not main:
   git switch fix/repair-committed-conflicts-20261209
2. Confirm the working tree is clean:
   git status --short
3. Extract this ZIP into the IntelliTriage repository root.

Apply (from repository root)
----------------------------
python .\intellitriage_visits_avpu_batch\apply_visits_avpu_integration.py

Verify
------
cd .\src\backend
python -m compileall -q .
python -m pytest test_clinical_observation_contract_integration.py test_adult_iitt_input.py test_adult_iitt_rules.py test_triage_engine.py -q
python -m pytest test_clinical_release_readiness_service.py -q
git diff --check

Database requirement
--------------------
Before sending an AVPU value through this route, verify that the existing
public.vital_signs table has an `avpu` column. This batch does not apply a SQL
migration because the deployed schema must be inspected first.

Security and clinical safeguards
--------------------------------
- GET visits remains restricted to nurse, doctor, and receptionist roles.
- AVPU accepts only A, V, P, or U.
- Existing authenticated access and recorded_by behaviour are unchanged.
- No automated clinical classification is enabled by this patch.
