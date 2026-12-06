# IntelliTriage – Triage API Integration Guide

## 1. Purpose

This document explains how the triage logic module will communicate with the existing IntelliTriage Flask backend.

**Member 3's responsibility:** Integrate the triage logic with the backend APIs. Existing backend modules should not be rewritten without coordination.

## 2. Technology

- Backend: Python Flask
- Database: Supabase
- Authentication: Supabase Authentication
- API format: REST
- Data format: JSON

## 3. Backend Base URL

For local development:

`http://127.0.0.1:5000`

## 4. Authentication

Protected API requests must include the authenticated user's access token.

Header:

`Authorization: Bearer YOUR_ACCESS_TOKEN`

Only authorized clinical staff roles, such as nurses and doctors, can access the clinical assessment endpoints.

## 5. Existing Triage APIs

### API 1: Evaluate an assessment

**Method:** POST

**Endpoint:**

`/api/triage/evaluate`

**Purpose:** Evaluates the patient information, symptoms and vital signs supplied in the request.

**Request body:**

```json
{
  "patient": {
    "age": 26,
    "gender": "Other"
  },
  "symptoms": [
    {
      "symptom_name": "fever",
      "duration": "3 days",
      "description": "Patient reports fever"
    }
  ],
  "vital_signs": {
    "temperature": 36.8,
    "heart_rate": 78,
    "respiratory_rate": 18,
    "systolic_bp": 120,
    "diastolic_bp": 80,
    "oxygen_saturation": 98
  }
}
```

**Current response behavior:**

- Validates assessment input.
- Checks missing information.
- Generates an assessment explanation.
- Returns an evaluation status.
- Does not currently perform clinical urgency classification.

A structurally valid assessment currently returns:

`evaluation_status: awaiting_clinical_rules`

`urgency_level: null`

### API 2: Evaluate using existing patient records

**Method:** POST

**Endpoint:**

`/api/triage/evaluate-from-records`

**Purpose:** Retrieves patient information, symptoms and vital signs from Supabase and evaluates the assessment.

**Request body:**

```json
{
  "patient_id": "PATIENT_UUID",
  "visit_id": "VISIT_UUID"
}
```

**Current behavior:**

1. Retrieves patient information.
2. Verifies that the visit belongs to the patient.
3. Retrieves recorded symptoms.
4. Retrieves the latest vital signs.
5. Checks assessment completeness.
6. Calls the triage evaluation service.
7. Returns the evaluation result.

### API 3: Retrieve an assessment

**Method:** GET

**Endpoint:**

`/api/triage/assessments/ASSESSMENT_ID`

**Purpose:** Retrieves a previously saved triage assessment.

### API 4: Retrieve patient assessment history

**Method:** GET

**Endpoint:**

`/api/triage/patients/PATIENT_ID/history`

**Purpose:** Retrieves the patient's previous triage assessments.

### API 5: Submit doctor feedback

**Method:** POST

**Endpoint:**

`/api/triage/assessments/ASSESSMENT_ID/feedback`

**Purpose:** Allows authorized doctors to submit feedback and corrections to an assessment.

Only doctors can submit this feedback.

## 6. Triage Logic Integration

Member 3 must integrate the approved triage logic with the existing backend evaluation service.

Current service file:

`services/triage_rules_service.py`

Current evaluation function:

`evaluate_triage_assessment(patient, symptoms, vital_signs)`

The current implementation is a foundation. It does not yet provide clinical urgency classification.

The integration must preserve the existing backend API contract.

Before integration, Member 3 and the backend developer must agree on:

- Input fields required by the triage logic.
- Output structure.
- Emergency, Urgent and Routine classification mapping.
- Red-flag output structure.
- Missing-information handling.
- Explanation format.
- Error handling.

Clinical rules and classification criteria must come from an approved, clinically reviewed protocol. They must not be invented.

## 7. Expected Assessment Output

The existing backend response includes:

- evaluation_status
- is_complete
- urgency_level
- possible_conditions
- red_flags
- missing_information
- explanation
- evaluated_at

Important: `urgency_level` is currently null until approved clinical rules are integrated.

## 8. Important Integration Rules

1. Do not rewrite existing Flask routes without coordination.
2. Do not change database table structures without discussion.
3. Preserve existing authentication and role checks.
4. Do not expose Supabase service-role credentials.
5. Do not invent clinical rules or thresholds.
6. Test the integration using sample data.
7. Keep clinical assessment results explainable.
8. Record integration changes and test results.
9. IntelliTriage supports clinical decisions and does not replace doctors.

## 9. Current Integration Status

| Component | Status |
|---|---|
| Flask backend | Implemented |
| Supabase integration | Implemented |
| Patient and visit retrieval | Implemented |
| Symptom retrieval | Implemented |
| Vital signs retrieval | Implemented |
| Missing information checking | Implemented |
| Prototype NLP extraction | Implemented |
| Assessment explanation foundation | Implemented |
| Clinical urgency classification | Pending |
| Clinically reviewed red-flag rules | Pending |
| Triage logic integration | Pending |
| Final integrated validation | Pending |

## 10. Coordination

Member 3 should coordinate with the backend developer before changing `triage_rules_service.py` or any existing triage API.

The integration should be tested through the existing Flask endpoints rather than creating a separate, disconnected backend.

## 11. Adult IITT Structured Clinical Observations

The triage engine supports an optional `clinical_observations` field.

This field allows clinical staff to submit structured observations
for the adult WHO Interagency Integrated Triage Tool framework.

### Request example

```json
{
  "patient": {
    "age": 26,
    "gender": "Other"
  },
  "symptoms": [
    {
      "symptom_name": "breathing difficulty"
    }
  ],
  "vital_signs": {
    "heart_rate": 78,
    "respiratory_rate": 18,
    "temperature": 36.8,
    "oxygen_saturation": 98,
    "avpu": "A"
  },
  "clinical_observations": [
    {
      "observation_name": "respiratory_distress",
      "status": "YES",
      "value": null,
      "unit": null,
      "notes": "Observation recorded by clinical staff",
      "recorded_at": null
    }
  ]
}
```

### Supported observation statuses

- YES: Observation is present.
- NO: Observation is absent.
- NOT_ASSESSED: Observation has not been assessed.
- UNKNOWN: Observation status cannot be established.

These states must remain distinct. Missing observations must never
automatically be interpreted as NO.

### Expected integration behavior

1. The Flask route accepts the optional `clinical_observations` field.
2. The route passes it to `run_triage_engine()`.
3. The engine validates the observations.
4. Valid observations are passed to the adult IITT rules framework.
5. Invalid observations produce an incomplete response.
6. Valid observations remain pending clinical approval.

### Clinical safety restriction

Automated RED, YELLOW and GREEN classification is not activated.

No automated urgency or department recommendation should be
presented as a clinically approved decision until the relevant
clinical protocols and mappings have been reviewed and approved.

The existing three-field assessment request remains supported.
