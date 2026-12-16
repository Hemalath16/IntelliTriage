# IntelliTriage – Agreed Nurse-to-Doctor Workflow

**Status:** Locked workflow for current integration work  
**Date recorded:** 16 December 2026

## 1. Purpose

Implement the real nurse-to-doctor referral and clinical review workflow. The application supports clinical staff decisions; it does not replace clinicians. Disease predictions remain research-only and must not determine triage urgency, treatment, or patient disposition.

## 2. End-to-end workflow

### Step 1 – Nurse completes the patient assessment

The nurse selects the patient and visit and records the available clinical information. The saved visit context may include patient details, symptoms and symptom descriptions, duration and severity, vital signs, structured observations, medical history, and a triage assessment.

Triage display rule:
- Show RED / YELLOW / GREEN only when a completed, validated triage assessment has been saved and the approved engine output supports that status.
- Otherwise show **Pending / Not classified**.
- Never derive triage urgency from a disease-prediction candidate or model score.

### Step 2 – Nurse generates and reviews the research prediction

The nurse triggers prediction using the saved visit symptoms. The current sparse model uses mapped symptom names only; it does not use vital signs or free-text symptom descriptions as model inputs.

Display the model output as research-only disease candidates. Scores are uncalibrated ranking scores, not probabilities or diagnoses. Keep the clinical limitations notice visible.

### Step 3 – Nurse sees only approved speciality mappings and real doctor availability

The backend matches prediction candidates against active, clinician-approved clinical speciality routes and current doctor availability/schedules.

- Use only approved, active mappings and approved priority records.
- Do not invent mappings, speciality routes, departments, doctors, or priorities.
- If no approved mapping exists, show **Awaiting Clinical Mapping** and do not offer a request-assignment action for that candidate.
- If no doctor is currently available, state that no currently available doctor was found.
- Do not use ML scores to choose speciality priority.
- Remove Research Demonstration Mode and all simulated patients/doctors/assignments from the actual nurse workflow.

### Step 4 – Nurse requests a doctor assignment

The nurse selects an eligible doctor from the approved recommendation and submits an assignment request.

API: `POST /api/nurse/doctor-assignments`

The backend validates patient/visit ownership, any supplied assessment relationship, active approved mapping, doctor's approved role and matching speciality, availability, active schedule, and duplicate active assignment constraints.

A successful assignment is stored with status **REQUESTED**. A request is not an accepted referral.

### Step 5 – Doctor sees a pending request (REQUESTED)

API: `GET /api/doctor/assignments/me`

The doctor sees only the basic referral information required to decide whether to accept or decline, for example:
- Patient identity summary needed to distinguish the referral.
- Chief complaint/referral summary, where included by the agreed API contract.
- Department and speciality.
- Referral date and REQUESTED status.
- Accept and Decline actions.

Before acceptance, the doctor must not be able to open or retrieve:
- Full clinical record.
- Detailed symptoms, observations, and vital signs.
- Medical history or saved triage assessment details.
- Disease prediction results.
- Prediction feedback form or feedback history.

The pending request card must not have a **View Patient Record** action.

### Step 6 – Doctor accepts or declines

API: `PATCH /api/doctor/assignments/<assignment_id>/respond`

- Accept changes status from `REQUESTED` to **ACCEPTED**.
- Decline changes status to **DECLINED**.
- Only the doctor assigned to that request can respond.
- Acceptance must continue to satisfy the backend's approved-doctor and availability/schedule checks.

After acceptance, refresh the doctor dashboard and load the clinical record and prediction. A declined assignment must not grant clinical-record or prediction access.

### Step 7 – Doctor reviews the accepted patient

Only the assigned doctor with status `ACCEPTED` (and, where retained as historical access, `COMPLETED`) may retrieve the full clinical record and research prediction.

Clinical record API: `GET /api/doctor/assignments/<assignment_id>/clinical-record`  
Prediction API: `GET /api/ml-demo/assignments/<assignment_id>/prediction`

The doctor can review patient and visit details, recorded symptoms, vital signs, structured observations, medical history, saved triage assessment (if available), and the research prediction. Missing information must be shown as not recorded/not available, not inferred.

### Step 8 – Doctor records prediction feedback and confirmed diagnosis

API: `POST /api/ml-demo/predictions/<prediction_id>/feedback`

Allowed feedback statuses:
- `CORRECT`
- `PARTIALLY_CORRECT`
- `INCORRECT`

Validation:
- A clinician-confirmed diagnosis is required for every status.
- Correction comments are required for `PARTIALLY_CORRECT` and `INCORRECT`.
- The feedback must be tied to the authenticated assigned doctor, accepted/completed assignment, exact patient and visit, prediction record, and model version.

Feedback is stored in `disease_prediction_feedback`. It is retained for offline, clinician-reviewed model evaluation. It does **not** automatically retrain or modify the live model.

### Step 9 – Nurse can view saved feedback history

The nurse prediction history should display doctor feedback associated with the saved prediction, including feedback status, confirmed diagnosis, notes (where provided), and timestamp, subject to the established role/access policy.

## 3. Assignment status and access matrix

| Status | Doctor can see request summary | Doctor can retrieve full clinical record | Doctor can retrieve prediction | Doctor can submit feedback |
|---|---:|---:|---:|---:|
| `REQUESTED` | Yes | No | No | No |
| `ACCEPTED` | Yes | Yes | Yes | Yes |
| `DECLINED` | Historical status only | No | No | No |
| `COMPLETED` | Historical status | Yes, as permitted for review/history | Yes, as permitted for review/history | Yes, if workflow permits revisions |

The frontend must enforce the same display flow, but backend authorization is authoritative. Because backend routes use an administrative Supabase client, explicit Flask permission checks are essential; RLS alone is not sufficient.

## 4. Work split

### Part 1 – Frontend and ML integration

1. Remove `ResearchDemonstrationMode` import and render from `NurseMlPredictionPanel.jsx`, and remove only CSS that is exclusively used by that demo.
2. Keep the actual nurse page focused on patient details, clinical information, research prediction, saved triage status, and approved doctor recommendations.
3. In `DoctorDashboard.jsx`, fetch clinical records and predictions only for `ACCEPTED` / permitted `COMPLETED` assignments, never for `REQUESTED`.
4. Remove the pending request's View Patient Record button. Show Accept and Decline only.
5. Permit opening the full review page only after acceptance (and historical completed access if supported).
6. Refresh the dashboard after Accept/Decline and then load the accepted patient's record and prediction.
7. Keep the feedback form hidden until the assignment is accepted and a prediction is available.
8. Keep frontend API request fields and routes aligned with the backend contract; coordinate before changing contracts.

### Part 2 – Backend and database integration

1. Keep one authoritative `POST /api/doctor/clinical-routes` approval handler.
2. Ensure `/api/doctor/assignments/me` returns pending assignment summaries without exposing full clinical data.
3. Ensure the clinical-record endpoint rejects `REQUESTED` and `DECLINED` assignments.
4. Ensure the assigned-prediction endpoint rejects `REQUESTED` and `DECLINED` assignments.
5. Ensure feedback accepts only `ACCEPTED` / allowed `COMPLETED` assignments and enforces confirmed-diagnosis/comments rules before database insertion.
6. Ensure prediction access RLS matches the acceptance rule, while retaining explicit backend authorization because service-role access can bypass RLS.
7. Ensure nurse assignment requests are based only on real approved mappings and actual availability/schedules.
8. Keep nurse feedback history access aligned with the agreed access policy.

## 5. Integration test and completion criteria

Use an existing test patient/visit, an existing active approved route, and a real approved doctor whose speciality matches the route and whose availability/schedule allow assignment. Do not create dummy mappings or simulated referrals to force a pass.

1. Nurse generates and saves a research prediction.
2. Nurse receives an approved speciality recommendation and available doctor.
3. Nurse requests the assignment; database status is `REQUESTED`.
4. Doctor dashboard displays the pending request and Accept/Decline actions.
5. While `REQUESTED`, attempts to retrieve clinical record and prediction are rejected by the backend.
6. Doctor accepts; status becomes `ACCEPTED`.
7. Doctor can now retrieve the full clinical record and prediction.
8. Doctor submits feedback with confirmed diagnosis; comments are also supplied for partial/incorrect feedback.
9. Feedback row is saved with correct prediction, patient, visit, assignment, doctor, and model version.
10. Nurse history displays the saved feedback.
11. Verify no automatic live model retraining occurred.

If there is no active approved mapping or no matching available doctor, the workflow must stop honestly at the mapping/availability stage. The absence of a doctor request in that case is expected; do not fabricate an assignment.

## 6. Current integration context recorded on 16 December 2026

- Local branch: `part2/fix-nurse-doctor-workflow-20261216`.
- Part 2 workflow patch was applied locally with backups; it has not been confirmed committed/pushed.
- The Flask import/route check reported exactly one `POST /api/doctor/clinical-routes` route after the patch.
- `python -m compileall -q .\src\backend` completed without errors.
- The Supabase function `public.can_doctor_access_prediction_visit(uuid,uuid,uuid,boolean)` was replaced so doctor prediction access requires assignment status `ACCEPTED` or `COMPLETED`.
- RLS was confirmed enabled on `public.disease_prediction_demo_results`.
- The current nurse screenshot showed candidate mappings as `AWAITING_CLINICAL_MAPPING`, no approved speciality groups, and no assignment request. The doctor dashboard showed zero pending/accepted assignments. No request was created; do not treat this as a doctor-dashboard failure until an eligible approved mapping exists and an assignment is successfully created.
- The actual nurse page still visibly rendered Research Demonstration Mode; Part 1 must remove it.
- The actual `DoctorDashboard.jsx` reviewed at the time still attempted clinical-record loading for `REQUESTED`, fetched prediction for all assignment statuses, and showed a View patient record button on pending requests. Part 1 must correct these behaviours.

