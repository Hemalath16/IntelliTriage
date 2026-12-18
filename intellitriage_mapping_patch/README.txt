INTELLITRIAGE — DISEASE CATALOGUE TO CLINICAL MAPPING PATCH

1. Extract this ZIP directly into:
   C:\Users\hemal\IntelliTriage

2. Open PowerShell at the repository root:
   cd C:\Users\hemal\IntelliTriage

3. Run:
   python .\intellitriage_mapping_patch\apply_mapping_catalogue_patch.py

The script makes timestamped backups in .intellitriage_backups before writing.
It updates only:
  src/backend/routes/clinical_mapping_approval.py
  src/frontend/src/pages/DoctorClinicalMappingApproval.jsx

It adds a doctor-authorized, read-only endpoint for model-supported disease labels,
then replaces free-text disease entry with a dropdown containing exact catalogue keys.
Already approved labels are disabled. The doctor still enters the department and a
clinical source reference and must explicitly confirm personal review.

Then verify:
  cd C:\Users\hemal\IntelliTriage\src\backend
  python -m py_compile .\routes\clinical_mapping_approval.py .\routes\doctor_routing.py

  cd C:\Users\hemal\IntelliTriage\src\frontend\src
  npm run lint
  npm run build

No GitHub changes are made. No clinical mappings are auto-approved.
