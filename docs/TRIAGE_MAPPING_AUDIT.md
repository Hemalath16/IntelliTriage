# IntelliTriage triage and doctor-mapping audit

## Scope

This audit records the existing workflow and the changes made to the nurse assessment page. It distinguishes software behavior from clinical validation. No ruleset or doctor route was clinically approved by this development work.

## Existing workflow

1. A nurse selects a patient and visit and opens or resumes an assessment session.
2. Symptoms and vital signs come from the visit's saved clinical records. Structured findings are saved separately against the assessment session.
3. `/api/ml-demo/predict` runs the separate research symptom model and saves a prediction record. Its model scores are not calibrated probabilities, diagnoses, or urgency levels.
4. `/api/triage/evaluate-from-records` loads patient context, visit symptoms, latest vital signs, and observations scoped to the exact assessment session. It calls `run_triage_engine`.
5. The adult IITT and reference-card evaluators return draft candidate findings only. `CLASSIFICATION_ENABLED` remains false; the final urgency and red-flags fields stay empty until clinical approval and release evidence exist.
6. A triage assessment is saved only by `/api/triage/assessments` when a completed engine output passes validation. The current draft-only engine does not meet that condition, so the endpoint correctly refuses to create a final classification.
7. `/api/nurse/doctor-recommendations/batch` looks up all prediction candidates in `clinical_specialty_routes`. Only active, doctor-approved mappings can produce doctor groups. Approved doctors must also match the specialty and be available during an active schedule.
8. The nurse submits a doctor assignment request only after every candidate has an approved route and an eligible doctor is available. The assigned doctor accepts the request before the full clinical record is exposed in the doctor dashboard.
9. Doctors can review candidate labels in Doctor Dashboard → Clinical Routing and add a mapping only after checking a clinical source. The server checks the doctor's approved profile and registered specialty. Model feedback is recorded separately and does not update the live model.

## Existing components

| Area | Implementation |
|---|---|
| Research disease prediction | `routes/ml_demo_prediction.py`, `services/sparse_symptom_prediction_service.py`, prediction-result migration(s) |
| Assessment inputs | `routes/triage.py`, `services/adult_iitt_input_service.py`, visit symptom/vital routes, assessment-scoped `clinical_observations` |
| Draft clinical rules | `services/adult_iitt_rules_service.py`, `services/adult_iitt_reference_card_service.py`, `services/triage_engine_service.py` |
| Clinical review traceability | `services/clinical_result_integration_service.py`, `services/clinical_rule_explanation_service.py`, WHO IITT mapping and test-matrix documents under `src/backend/docs/` |
| Final triage persistence | `triage_assessments`, gated by completed and validated engine output |
| Approved disease-to-specialty routes | `clinical_specialty_routes`; approval requires an approved doctor, matching registered specialty, source reference, and explicit clinical-review confirmation |
| Specialty priority | `clinical_specialty_route_priorities`; priority requires clinician-approved evidence and is not derived from model scores |
| Availability and assignment | `doctor_availability`, `doctor_schedules`, `doctor_assignments`; nurse confirmation and doctor acceptance are separate steps |
| Doctor dashboard | `/dashboard` selects `DoctorDashboard` from the authenticated staff role; `/doctor/clinical-mappings` is the route review page |

## Current severity and route behavior

- The project uses RED / YELLOW / GREEN terminology in the draft adult IITT review and maps these structurally to Emergency / Urgent / Routine in the documented interface. The supervisor review checklist remains pending. Automated use is disabled, so these categories are not assigned by the current draft evaluator.
- Draft rule matches and draft vital-sign findings are not copied into final triage fields. Missing or unknown observations are retained and do not establish low acuity.
- The route registry is authoritative for nurse-facing doctor recommendations. The live assessment page returned `UNMAPPED` / `AWAITING_CLINICAL_MAPPING` for its current candidates; the recommendation endpoint therefore returned no doctors and correctly blocked assignment.
- Academic/demo mappings are stored separately in `demo_specialty_routes`. They are explicitly excluded from clinically approved routing and must not be used to fill the clinical registry automatically.

## Integration gaps found and addressed

- The nurse page previously fetched saved completed triage only. When no final assessment existed, it displayed three empty colour cards and discarded the draft evaluator's review result. The page now calls `/api/triage/evaluate-from-records` for the saved assessment session and displays the draft candidates, vital findings, ruleset version, and missing/unknown information with explicit pending-review labels. Empty draft results explicitly state that this does not establish low acuity.
- The nurse page previously stated that doctor mapping was unavailable but did not make the next review step clear. It now explains that an approved doctor can review every prediction candidate in Doctor Dashboard → Clinical Routing and must cite a clinical source. Assignment remains blocked while candidate mappings are incomplete.
- The map-to-doctor pipeline itself already validates approved route, doctor profile, availability, schedule, and nurse confirmation. It must not infer missing clinical routes from ML labels or scores.

## Approval and deployment blockers

1. Clinical supervisor review of the WHO source version, rule interpretation, input contract, mapping policy, and test scenarios is still pending in `src/backend/docs/CLINICAL_SUPERVISOR_REVIEW_CHECKLIST.md`.
2. The release-readiness service requires authenticated evidence, clinical scenario coverage, and clinical validation before automated classification can be enabled. Software tests alone do not satisfy those gates.
3. Each condition that should route clinically needs an approved `clinical_specialty_routes` row from a qualified doctor with a matching registered specialty and cited clinical source. A generic dataset cannot supply this approval.
4. Doctor assignments also require actual approved doctor profiles and current availability/schedules. This audit does not create demo assignments or fabricate doctor records.

## API contracts inspected

- `POST /api/triage/evaluate-from-records`: returns the current draft/incomplete/completed evaluation for the exact patient, visit, and assessment IDs.
- `POST /api/triage/assessments`: saves only completed, schema-valid triage output.
- `GET /api/triage/assessments/{assessment_id}`: retrieves a saved final triage assessment or returns `NOT_SAVED`.
- `POST /api/nurse/doctor-recommendations/batch`: returns candidate mapping statuses, mapped specialty groups, eligibility, and route-priority status.
- `POST /api/nurse/doctor-assignments`: creates an assignment only after candidate routes, doctor eligibility, visit linkage, and current schedule checks pass.
- `GET /api/doctor/assignments/me`: supplies the authenticated doctor's assignment queue. Accepted assignments expose the clinical record and research prediction in the doctor workspace.
- `GET /api/doctor/clinical-mapping-candidates` and `POST /api/doctor/clinical-routes`: clinician-only mapping review workflow.

## Dataset and model decision

No dataset was downloaded and no model was retrained for triage. Training an ML classifier to assign emergency severity would conflict with the project requirement that urgency be independently determined by an approved clinical protocol. The existing disease model remains research-only. A dataset also cannot replace local clinical review of disease-to-specialty mappings.
