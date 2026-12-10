# IntelliTriage Nurse Workflow + Doctor Routing Upgrade

This is a code package for the existing IntelliTriage React + Flask + Supabase repository. It is not a PDF/specification-only package.

## What this package installs

### Frontend

- Replaces the static Nurse Dashboard with live patient/visit metrics, recent visits, doctor directory, availability badges and navigation to clinical review.
- Adds a doctor self-service page for status and weekly duty schedules.
- Adds a Nurse Clinical Review page that saves assessment-scoped structured observations, calls the existing `/api/triage/evaluate-from-records` endpoint and shows its draft candidate matches and unresolved/missing data.
- Connects Symptom Assessment to `POST /api/clinical/symptoms`.
- Connects Vital Signs and AVPU to `POST /api/nurse/visits/{visit_id}/vitals`.
- Connects Medical History to the existing clinical-record API.
- Adds doctor availability and clinical-review routes to `App.jsx`.
- Adds the Availability card to the Doctor Dashboard.
- Corrects the VisitCreation token source to the project's current `sessionStorage` authentication contract.

### Backend

- Adds `/api/nurse/dashboard/overview`.
- Adds doctor self-service availability and weekly schedule endpoints.
- Adds nurse-facing approved-doctor availability directory.
- Adds speciality recommendation endpoint using only active, clinically approved rows in `clinical_specialty_routes`.
- Adds nurse-created assignment requests and doctor accept/decline endpoints.
- Adds an administrator availability directory and override endpoint so verified late arrival/break status can be recorded when a doctor has not logged in.
- Keeps existing Adult IITT evaluator and triage classification settings unchanged.

### Database

Migration name: `20261211_nurse_routing_availability.sql`

Tables created:

- `doctor_schedules`
- `doctor_availability`
- `doctor_availability_events`
- `clinical_specialty_routes`
- `doctor_assignments`

No speciality mappings are seeded. A qualified clinical supervisor must approve each mapping, provide a source reference, and activate it before recommendations can be returned.

## Installation — one shot

1. Make a local backup or commit your current working changes. Do not discard existing uncommitted work.
2. Extract this ZIP into the IntelliTriage repository root, so `install.py` is beside the existing `src` folder.
3. Open PowerShell at the repository root and run:

```powershell
python install.py
```

The installer backs up existing destination files under `.intellitriage_backups/nurse_workflow_<timestamp>` before replacing them. It patches `src/backend/app.py` and `src/frontend/src/App.jsx` idempotently rather than replacing the whole files.

4. Open Supabase SQL Editor. Create a query named `20261211_nurse_routing_availability.sql`, paste the complete contents of `src/backend/migrations/20261211_nurse_routing_availability.sql`, and execute it. Review the target schema before execution. The migration references the existing `public.patients`, `public.visits`, `public.staff_profiles`, `public.user_roles`, and Supabase `auth.users` tables.
5. Activate the backend virtual environment and install timezone database support (needed on some Windows Python installations):

```powershell
cd C:\Users\<your-user>\IntelliTriage\src\backend
.\.venv\Scripts\Activate.ps1
python -m pip install tzdata
```

6. Run backend verification and start Flask:

```powershell
python -m compileall -q .
python -m unittest discover -s tests -p "test_doctor_availability_service.py" -v
python app.py
```

7. In another terminal, build and start React:

```powershell
cd C:\Users\<your-user>\IntelliTriage\src\frontend
npm run build
npm run dev
```

## API endpoints added

| Method | Endpoint | Role | Purpose |
|---|---|---|---|
| GET | `/api/nurse/dashboard/overview` | Nurse | Dashboard stats, recent visits and approved doctors |
| GET | `/api/doctor/availability/me` | Doctor | Read own status |
| PATCH | `/api/doctor/availability/me` | Doctor | Update own status |
| GET | `/api/doctor/schedules/me` | Doctor | Read own weekly shifts |
| POST | `/api/doctor/schedules/me` | Doctor | Add own shift |
| DELETE | `/api/doctor/schedules/me/{schedule_id}` | Doctor | Remove own shift |
| GET | `/api/admin/doctors/availability` | Admin | List approved doctors and their current statuses |
| PATCH | `/api/admin/doctors/{doctor_user_id}/availability` | Admin | Record verified availability override / late status |
| GET | `/api/nurse/clinical-routes` | Nurse/Doctor | List active approved mappings |
| POST | `/api/nurse/doctor-recommendations` | Nurse | Match approved speciality mapping to currently available doctors |
| POST | `/api/nurse/doctor-assignments` | Nurse | Create a doctor assignment request |
| PATCH | `/api/doctor/assignments/{assignment_id}/respond` | Doctor | Accept or decline a request |

### Status meanings

`AVAILABLE`, `BUSY`, `ON_BREAK`, `LATE`, `UNAVAILABLE`, `ON_CALL`.

If no availability record exists, the status is `STATUS_NOT_RECORDED`; missing status is never treated as available. Recommendation requires `AVAILABLE` plus an active schedule. `ON_CALL` is not included as a normal available match. A doctor must accept an assignment request before it is treated as confirmed.

## Approved speciality route setup

The migration intentionally creates an empty mapping table. Do not populate it with guessed symptom-to-speciality relationships. The responsible clinical supervisor must approve each row and cite the clinical/facility source used.

Use this insert shape only after approval:

```sql
INSERT INTO public.clinical_specialty_routes (
    presentation_key,
    department,
    speciality,
    approval_status,
    source_reference,
    approved_by,
    approved_at,
    is_active
)
VALUES (
    '<approved-presentation-key>',
    '<approved-department>',
    '<approved-speciality>',
    'APPROVED',
    '<clinical-supervisor-approved-source-reference>',
    '<approved-supervisor-auth-user-uuid>',
    now(),
    true
);
```

Do not use the placeholders literally. The key and speciality must match the approved clinical mapping and the doctors' recorded `staff_profiles.specialization` values.

## Nurse workflow

1. Select a registered patient.
2. Create a visit using the existing Create Visit page.
3. Save symptoms. The Symptom Assessment page now writes to `patient_symptoms`.
4. Save vital signs/AVPU. The Vital Signs page now writes to `vital_signs`.
5. Open **Clinical Review**. Select the same patient and visit.
6. The page creates one assessment-session UUID. Reuse it for all structured observation entries in that session.
7. Enter canonical observation codes from the repository's approved observation catalogue. The backend stores these under `clinical_observations` and associates them with that assessment ID.
8. Run the review. The existing evaluator returns `evaluation_status`, candidate matches, high-risk vital-sign findings, unresolved criteria and missing information.
9. If a clinically approved speciality mapping exists, select its key, get current matching doctors and request an assignment. The doctor must accept it.

If required patient age, symptoms, vital signs or AVPU are missing, the evaluator can return `incomplete`. This is expected; do not fill missing values with invented/default clinical values.

## Clinical limitations — do not bypass

- The repository's Adult IITT and reference-card services are in draft/shadow mode. The package does not turn on RED/YELLOW/GREEN classification or Emergency/Urgent/Routine urgency.
- Candidate matches are not a final triage category, diagnosis or emergency decision. Continue the facility's emergency escalation process and require clinician review.
- No approved disease-prediction model is present in the repository. This package does not invent disease predictions or probabilities. A separate clinically governed model, dataset, validation and approval process is required.
- Doctor speciality matching only uses a mapping explicitly marked `APPROVED` and `is_active=true`. No guessed mappings are supplied.
- Availability is operational status entered by a doctor or an administrator. `LATE` requires an explicit verified update; it is not inferred by the AI. Break return times are estimates supplied by staff.
- Assignment creation rechecks status and current shift, but this API-level check is not an atomic lock/reservation against concurrent requests. Production deployment should move final assignment acceptance/locking into a transactional database function and integrate actual attendance/roster events.
- Nurse-facing patient/clinical pages continue to rely on the existing backend authentication and RLS configuration. Never expose the service-role key to React.

## Test checklist

- Nurse login remains functional.
- Nurse Dashboard loads patient, visit and approved doctor counts.
- Recent visits open the correct patient/visit context.
- Symptom form saves a row to `patient_symptoms`.
- Vital-sign form saves numeric values and AVPU to `vital_signs`.
- Clinical Review saves observations with one assessment ID per session.
- Existing triage endpoint returns draft/shadow review information; no final urgency is shown.
- Doctor can update status and add/remove schedules.
- Nurse directory shows `STATUS_NOT_RECORDED` for doctors without an availability record.
- Recommendation returns no doctor when there is no approved route, no active shift or no AVAILABLE doctor.
- Nurse assignment request requires an approved mapping, matching speciality, AVAILABLE status and active shift.
- Doctor can accept or decline their own request.
- Admin override can record a verified LATE or ON_BREAK status with a reason and expected return time.
- Existing Admin registration, staff approval and doctor/nurse login still work.

## Rollback

The installer stores prior versions in `.intellitriage_backups`. To roll back, restore the desired file copies from the most recent backup folder. Do not drop the new database tables as a routine rollback; retain them unless the team explicitly decides to remove the feature and has backed up associated data.
