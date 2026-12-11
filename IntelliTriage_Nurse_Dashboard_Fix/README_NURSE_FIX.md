# IntelliTriage – Nurse Dashboard and Visit Navigation Fix

This small patch fixes the nurse dashboard's dependency on the doctor-availability table and separates the nurse's patient list from the create-visit workflow.

## What changes

1. **Dashboard overview:** patient and visit metrics/recent visits load even when the optional `doctor_availability` table is not present yet. The dashboard returns and displays a warning explaining which Supabase migration enables doctor availability.
2. **Navigation:** `Patients` continues to open `/registered-patients`. `Create Visit` now opens `/create-visit`.
3. **Patient selection:** when `/create-visit` is opened from the nurse sidebar, the page loads the nurse's registered-patient list and provides a searchable patient selector. When opened from an existing patient record, the passed patient is kept selected.
4. **Conflict cleanup:** the replacement `VisitCreation.jsx` removes the Git merge-conflict markers present in the current GitHub `main` version.

**Permission note:** patient registration is currently restricted to the receptionist role by `src/backend/routes/patients.py`. This patch does not grant nurses permission to register new patient records. Nurses can select an existing patient and create a visit. The receptionist workspace keeps `Register Patient` and `Registered Patients` as separate routes.

## Install

1. Download `IntelliTriage_Nurse_Dashboard_Fix.zip` and extract it.
2. Open PowerShell in the local repository root, the folder containing `src`.
3. Run:

```powershell
python .\IntelliTriage_Nurse_Dashboard_Fix\install.py
```

The installer creates a timestamped backup under `.intellitriage_backups` before replacing files. It checks the source fragments before writing and restores backups if a write fails.

If your extracted folder has a different name or is not beside `src`, run the installer with an explicit project path:

```powershell
python .\IntelliTriage_Nurse_Dashboard_Fix\install.py --project C:\Users\hemal\IntelliTriage
```

## Verify

Backend, in a PowerShell terminal:

```powershell
cd C:\Users\hemal\IntelliTriage\src\backend
.\.venv\Scripts\Activate.ps1
python -m compileall -q .
python -m unittest discover -s tests -v
python app.py
```

Frontend, in a second PowerShell terminal:

```powershell
cd C:\Users\hemal\IntelliTriage\src\frontend
npm run build
npm run dev
```

## Supabase doctor availability

The nurse dashboard overview should still load if doctor availability is not configured. If the dashboard displays the new availability warning and the doctor directory needs to be enabled, apply this existing project migration in the Supabase SQL Editor:

`src/backend/migrations/20261211_nurse_routing_availability.sql`

Do not run an alternate schema or delete records to suppress a migration error. If the dashboard still returns an error after this patch, inspect the backend terminal for `NURSE DASHBOARD CORE OVERVIEW ERROR` and share that exact exception; the browser intentionally receives a generic message rather than raw database details.

## Scope and validation

The patch only changes the nurse dashboard route wiring, nurse visit patient-selection page, nurse dashboard overview endpoint, and related CSS. It does not alter the clinical assessment rules, triage classification status, patient-registration permissions, or existing database records.

The installer includes local backups. After installation, run the verification commands above; this package cannot verify your local Supabase credentials or live database state.
