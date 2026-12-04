# IntelliTriage – Triage Engine Integration Contract

## 1. Purpose

This document defines the interface between the IntelliTriage Flask backend and the clinical triage engine.

The backend is responsible for collecting, validating and storing assessment information. The integrated clinical engine provides urgency classification, red-flag identification, possible conditions and explanations.

The integration must follow clinically reviewed and approved protocols.

## 2. Technology

- Backend: Python and Flask
- Database: Supabase
- Integration interface: Python service module
- Expected classification values: Emergency, Urgent, Routine

## 3. Input format

The triage engine receives three inputs:

### Patient information

```json
{
  "age": 35,
  "gender": "Female"
}
```

Age may be supplied directly or derived from date of birth by the backend.

### Symptoms

```json
[
  {
    "symptom_name": "fever",
    "duration": "3 days",
    "description": "Patient reports fever",
    "severity": null
  }
]
```

### Vital signs

```json
{
  "temperature": 38.0,
  "heart_rate": 90,
  "respiratory_rate": 20,
  "systolic_bp": 120,
  "diastolic_bp": 80,
  "oxygen_saturation": 98
}
```

Missing values must remain identifiable as missing. They must not be replaced with invented measurements.

## 4. Expected engine output

The integrated engine must return a Python dictionary with this structure:

```json
{
  "evaluation_status": "completed",
  "urgency_level": "Urgent",
  "possible_conditions": [],
  "red_flags": [],
  "missing_information": [],
  "explanation": {
    "summary": "Clinical assessment explanation",
    "clinical_rule_explanation": "Explanation based on the approved protocol"
  }
}
```

The example is an interface illustration only. It is not a clinical prediction or an approved clinical rule.

## 5. Output validation

The backend must verify:

- Output is a dictionary.
- Urgency is Emergency, Urgent or Routine.
- Red flags are returned as a list.
- Possible conditions are returned as a list.
- Missing information is returned as a list.
- Explanation is returned as an object.
- The engine has completed its evaluation successfully.

Invalid or incomplete output must not be saved as a completed clinical assessment.

## 6. Safety requirements

1. Clinical rules must come from approved and reviewed protocols.
2. Red flags must not be invented.
3. Missing information must be reported accurately.
4. The engine must not silently classify an incomplete assessment as Routine.
5. Emergency overrides must follow the approved clinical protocol.
6. The system supports clinical decisions and does not replace healthcare professionals.
7. Every completed assessment must retain its explanation and evaluation status.

## 7. Integration responsibilities

### Backend developer

- Maintain the Flask API.
- Validate incoming information.
- Validate engine output.
- Store completed assessments.
- Handle authentication and authorization.
- Preserve assessment history.

### Clinical triage integration

- Connect the approved clinical engine to the backend interface.
- Map engine inputs and outputs to the agreed contract.
- Verify compatibility with the backend.
- Report integration errors.
- Coordinate clinical validation with the responsible project team.

## 8. Current implementation status

The backend currently provides:

- Assessment input validation.
- Missing information detection.
- Assessment storage.
- Explanation structure.
- Triage engine interface.
- Output structure validation.

The following are not yet implemented or connected:

- Approved clinical urgency classification.
- Validated red-flag detection.
- Actual ML-based classification.
- Completed clinical engine integration.
- Clinical validation of predictions.

## 9. Integration principle

The backend must never generate a completed clinical prediction when the approved clinical engine is unavailable.

The status must remain pending until valid clinical engine output is received and validated.