# IntelliTriage Nurse Dashboard and Workflow Integration Upgrade

This package is built against the current `main` branch of `Hemalath16/IntelliTriage`.
It extends the existing Nurse Dashboard, clinical review, doctor availability, speciality-routing and medical-history workflows. It does not introduce duplicate APIs or a second triage engine.

## What the repository already had

The current repository already registers these Flask blueprints in `src/backend/app.py`:

- `nurse_dashboard_bp` — `GET /api/nurse/dashboard/overview`
- `doctor_availability_bp` — doctor self-status, schedules, and Admin availability updates
- `doctor_routing_bp` — approved speciality routes, recommendations, nurse assignment requests, and doctor responses

The existing nurse forms already call:

- `POST /api/clinical/symptoms`
- `POST /api/nurse/visits/<visit_id>/vitals`
- `POST /api/clinical/medical-history`
- `POST /api/nurse/visits/<visit_id>/observations`
- `POST /api/triage/evaluate-from-records`

The package preserves those contracts.

## Included changes

### Frontend full replacements

- `src/frontend/src/pages/dashboards/NurseDashboard.jsx`
- `src/frontend/src/pages/dashboards/NurseDashboard.css`
- `src/frontend/src/pages/NurseClinicalReview.jsx`
- `src/frontend/src/pages/NurseClinicalReview.css`
- `src/frontend/src/pages/DoctorAvailability.jsx`
- `src/frontend/src/pages/DoctorAvailability.css`
- `src/frontend/src/pages/MedicalHistory.jsx`
- `src/frontend/src/pages/MedicalHistory.css`
- `src/frontend/src/pages/NurseFormsTypography.css`

UI updates retain the navy/teal palette. Typography is normalised to readable web sizes (typically 13–16 px body/control text, 19–30 px section/page headings). Availability and observation status controls use distinct selected colours and `aria-pressed` states.

### Existing file patches

- `src/backend/routes/doctor_routing.py`: doctor recommendations exclude doctors with a pending or accepted assignment; the assignment request rechecks this state; doctors cannot accept a second active assignment; an assigned doctor can mark an accepted assignment completed. Concurrent assignment requests return HTTP 409 when the database guard catches a race.
- `src/backend/routes/nurse_dashboard.py`: the nurse directory distinguishes self-reported status from effective routing status, including pending/accepted assignments, outside-shift and missing-schedule states.
- `src/frontend/src/pages/VisitCreation.jsx`: removes the committed access-token merge-conflict block, keeping the current `sessionStorage` token key used by Login.
- `src/frontend/src/pages/SymptomAssessment.jsx` and `src/frontend/src/pages/VitalSigns.jsx`: add the shared readability stylesheet without changing their API behaviour.

The installer backs up every file before replacing or patching it.

## One-shot installation

1. Download this ZIP.
2. Extract it into the repository root `C:\Users\hemal\IntelliTriage` (so the folder `IntelliTriage_Nurse_Integration_Upgrade` sits beside `src`).
3. From PowerShell at the repository root run:

```powershell
python .\IntelliTriage_Nurse_Integration_Upgrade\install.py
```

The installer verifies that the existing Nurse Dashboard, Doctor Availability and Doctor Routing blueprints and frontend routes are registered before applying changes. It stops rather than guessing when the repository structure differs.

Backup folder: `.intellitriage_backups\nurse_upgrade_<timestamp>`.

## Database requirements

This package assumes the existing Supabase migration `20261211_nurse_routing_availability.sql` has already been applied and these tables exist:

- `doctor_schedules`
- `doctor_availability`
- `doctor_availability_events`
- `clinical_specialty_routes`
- `doctor_assignments`

No new table is required by this package. The assignment completion endpoint changes an existing `doctor_assignments.assignment_status` from `ACCEPTED` to `COMPLETED`, which is already an allowed status in the base migration.

**Required after the base routing migration:** execute `src/backend/migrations/20261211_doctor_assignment_active_guard.sql` in Supabase SQL Editor. Query name: `20261211_doctor_assignment_active_guard.sql`. It checks for existing duplicate outstanding assignments, then creates a partial unique index so one doctor cannot receive multiple `REQUESTED`/`ACCEPTED` assignment requests, including concurrent requests. If it reports existing duplicates, resolve them according to facility records before rerunning; the migration does not delete or modify assignments.

The installer also corrects the comment in the committed base migration to match the frontend/Python convention (Monday=0 through Sunday=6). Optional SQL query name: `20261211_doctor_schedule_weekday_convention.sql`. Run it in Supabase if you want the database column comment updated too; it does not alter schedule records.

Do not execute the placeholder `INSERT` values from any earlier example as approved clinical mappings. `clinical_specialty_routes` must contain only supervisor-reviewed mappings with a genuine source reference.

## Backend start and tests

From PowerShell:

```powershell
cd C:\Users\hemal\IntelliTriage\src\backend
.\.venv\Scripts\Activate.ps1
python -m compileall -q .
python -m unittest discover -s tests -v
python app.py
```

The existing availability helper tests should run. If a different virtual environment is used, install `requirements.txt` in that environment first.

## Frontend build and start

Open a second terminal:

```powershell
cd C:\Users\hemal\IntelliTriage\src\frontend
npm run build
npm run dev
```

## Recommended integration test sequence

Use synthetic patient/visit data only; do not put real patient information into development tests.

1. Log in as an approved nurse. The Nurse Dashboard should load patient/visit counts and approved doctors.
2. Create a synthetic patient visit.
3. Save a symptom through Symptom Assessment.
4. Save test vital measurements and AVPU against the same visit.
5. Open Clinical Review. Confirm the patient/visit context and assessment ID. Add one or more observations from the evaluator's supported list, mark each `YES`, `NO`, `UNKNOWN` or `NOT_ASSESSED`, save, and evaluate.
6. Confirm the response is draft/shadow mode, `classification_enabled` is false, and `urgency_level` is not assigned.
7. If the clinical supervisor has configured approved speciality routes, request doctor recommendations. Without an approved route, the API should return `AWAITING_CLINICAL_MAPPING`.
8. Test a doctor status as `ON_BREAK` or `LATE`, with an expected return timestamp. That doctor must not appear as currently available.
9. Set an approved doctor to `AVAILABLE` and add an active schedule for the current local day/time. A matching doctor may appear as available if they have no pending or accepted assignment.
10. Request an assignment as the nurse. The doctor sees the request, accepts it, and can later mark it completed. The backend rechecks status and duty schedule before assignment/acceptance.
11. Check the nurse directory and status filters: Available, Busy, On break, Late, Unavailable, On call, and Not recorded.
12. Log in as an approved doctor and confirm their status and schedule page remains functional.

## Clinical and operational boundaries

- Existing Adult IITT evaluation remains **DRAFT / SHADOW ONLY**. This package does not enable final RED/YELLOW/GREEN or Emergency/Urgent/Routine classification.
- The current repository does not contain an independently validated disease prediction model. The UI continues to say disease prediction is not enabled.
- Speciality routing only uses mappings where `approval_status='APPROVED'` and `is_active=true`.
- Availability is doctor/admin-entered operational information; it is not automatic attendance detection. The system does not infer lunch or late arrival unless a status and expected return are recorded.
- Emergency escalation must follow the facility's approved process and must not wait for a preferred doctor.

## Files deliberately not replaced

The installer does not replace `src/backend/app.py`, `routes/nurse.py`, `routes/triage.py`, `routes/clinical_records.py`, `services/triage_engine_service.py`, the Adult IITT rules, staff approval, authentication, Admin Dashboard or Doctor Dashboard. The route blueprints already exist in the repository; only the targeted doctor-assignment safeguards are patched.
