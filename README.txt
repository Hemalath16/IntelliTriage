INTELLITRIAGE — ACADEMIC DEMO ROUTING PACKAGE

Purpose
-------
Adds a separate academic demonstration-routing path for the existing approved test-doctor accounts.
It does NOT insert fake rows into clinical_specialty_routes and does NOT change the clinically approved routing path.
Every demo mapping and assignment is labelled ACADEMIC_DEMO_ONLY / not clinically validated.

Package contents
----------------
Apply_Academic_Demo_Routing.ps1
  Guarded installer. Registers the new blueprint and copies the backend route and SQL migration.

demo_routing.py
  New backend routes for test-doctor demo mappings, nurse demo recommendations and demo assignment creation.

20261216_academic_demo_routing.sql
  Creates the separate demo_specialty_routes table. This SQL is NOT run by the installer.

Install
-------
1. Extract the COMPLETE ZIP into D:\IntelliTriage, preserving the files at the ZIP root.
2. Open PowerShell with the IntelliTriage backend virtual environment activated.
3. Run:
     cd D:\IntelliTriage
     powershell -NoProfile -ExecutionPolicy Bypass -File .\Apply_Academic_Demo_Routing.ps1
4. Check that the installer reports all three demo routes registered.

Database
--------
After a successful install, open this migration in VS Code:
  src\backend\migrations\20261216_academic_demo_routing.sql
Apply it once in Supabase SQL Editor using query name:
  PART2_20261216_ACADEMIC_DEMO_ROUTING
This is a MUTATION: it creates a new isolated table, enables RLS, denies browser-role direct access, and grants access only to service_role.
Do not run it until the installer succeeds.

New API contracts
-----------------
Doctor creates own demo mapping:
  POST /api/doctor/demo-routing/mappings
  {"presentation_key":"pneumonia","display_name":"Pneumonia","department":"<demonstration department chosen by project team>"}
  The speciality is taken from the logged-in approved test doctor's staff profile.

Doctor lists own demo mappings:
  GET /api/doctor/demo-routing/mappings

Doctor activates/deactivates own mapping:
  PATCH /api/doctor/demo-routing/mappings/<mapping_id>
  {"is_active":true}

Nurse requests demo recommendations:
  POST /api/nurse/demo-routing/recommendations/batch
  {"candidates":[{"presentation_key":"pneumonia","display_name":"Pneumonia"}]}

Nurse creates demo assignment:
  POST /api/nurse/demo-routing/assignments
  {
    "patient_id":"<patient UUID>",
    "visit_id":"<visit UUID>",
    "assessment_id":"<assessment UUID or null>",
    "doctor_user_id":"<doctor UUID>",
    "speciality":"<selected recommendation speciality>",
    "department":"<selected recommendation department>",
    "presentation_keys":["pneumonia"]
  }

The demo assignment is inserted into the existing doctor_assignments table with status REQUESTED and a routing_reason beginning ACADEMIC_DEMO_ONLY. This intentionally reuses the existing doctor inbox, accept/decline, clinical-record, prediction and feedback workflow.

Frontend coordination required
------------------------------
The nurse frontend must explicitly call the demo recommendation endpoint and the demo assignment endpoint. Do not switch the existing clinical endpoint silently. The nurse page must display the demo-only notice and label each result as not clinically validated.
The doctor mapping screen needs a separate Academic Demo Mapping section that calls the new doctor demo-mapping endpoints. Do not relabel the clinical mapping form as demo mapping.

Important
---------
No mappings are pre-seeded. The test doctors must configure their demonstration mappings through the new demo mapping endpoint/UI. The project team chooses the display department and speciality association for its synthetic demonstration configuration; do not describe those associations as clinically validated.
The existing approved clinical routing table remains empty and unchanged.
