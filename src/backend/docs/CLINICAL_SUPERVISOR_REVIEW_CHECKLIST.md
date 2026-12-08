# IntelliTriage – Clinical Supervisor Review and Approval Checklist

## 1. Project Information

- Project: IntelliTriage – AI-Based Clinical Triage Assistant
- Module: Clinical Triage Logic
- Clinical protocol: WHO Interagency Integrated Triage Tool (Adult)
- Patient age group: 12 years and above
- Developer responsibility: Member 3 – Clinical Research and Triage Logic
- Review status: Pending supervisor evaluation

## 2. Purpose of Review

To evaluate the clinical research, proposed triage criteria, urgency classification design, clinical input requirements, test coverage and safety measures of IntelliTriage.

This review is intended to identify corrections and obtain appropriate approval before automated clinical classification is enabled.

## 3. WHO Protocol Verification

| Review item | Supervisor decision | Comments |
|---|---|---|
| Adult IITT source is appropriate | Pending | |
| Adult age eligibility is correct | Pending | |
| RED criteria are correctly interpreted | Pending | |
| YELLOW criteria are correctly interpreted | Pending | |
| GREEN criteria are correctly interpreted | Pending | |
| Classification priority is correct | Pending | |
| Reference Card definitions are correct | Pending | |

## 4. Clinical Rule Review

| Review item | Supervisor decision | Comments |
|---|---|---|
| Airway and breathing criteria | Pending | |
| Circulation criteria | Pending | |
| Disability criteria | Pending | |
| Other RED criteria | Pending | |
| Pregnancy-related criteria | Pending | |
| YELLOW criteria | Pending | |
| High-risk vital signs | Pending | |
| High-risk trauma criteria | Pending | |
| Major burns criteria | Pending | |
| Threatened limb criteria | Pending | |
| High-risk ingestion and exposure | Pending | |

## 5. Clinical Input Validation

| Review item | Supervisor decision | Comments |
|---|---|---|
| Patient age validation | Pending | |
| Symptom information requirements | Pending | |
| Vital-sign requirements | Pending | |
| AVPU validation | Pending | |
| Pregnancy-status handling | Pending | |
| Structured clinical observations | Pending | |
| Missing information handling | Pending | |
| Contradictory information handling | Pending | |

## 6. Urgency Classification Mapping

Proposed technical mapping:

| WHO category | IntelliTriage urgency |
|---|---|
| RED | Emergency |
| YELLOW | Urgent |
| GREEN | Routine |

Supervisor review:

- Is the proposed mapping appropriate? Pending
- Are the category descriptions appropriate? Pending
- Are the explanations sufficient? Pending
- Are escalation and clinician-review requirements appropriate? Pending

## 7. Department and Speciality Recommendations

| Review item | Supervisor decision | Comments |
|---|---|---|
| Department recommendation approach | Pending | |
| Speciality recommendation approach | Pending | |
| Clinical presentation mapping | Pending | |
| Recommendation explanations | Pending | |
| Clinician override and review | Pending | |

## 8. Clinical Test Case Review

The project currently contains a planned clinical test-case matrix with 91 scenarios.

The supervisor is requested to review:

- RED criterion coverage.
- YELLOW criterion coverage.
- High-risk vital-sign scenarios.
- Pregnancy-related scenarios.
- Reference Card scenarios.
- Missing and invalid observations.
- Contradictory information.
- Classification priority.
- Result explanations and traceability.

Review status: Pending.

Note: The 91 scenarios are planned test cases, not completed clinical validation results.

## 9. Clinical Safety Review

| Safety requirement | Supervisor decision | Comments |
|---|---|---|
| RED criteria take priority | Pending | |
| Missing observations are not treated as negative | Pending | |
| GREEN is not assigned with incomplete required information | Pending | |
| High-risk findings trigger clinician review | Pending | |
| Invalid observations are rejected | Pending | |
| Classification explanations are auditable | Pending | |
| Clinicians can review and override recommendations | Pending | |
| System does not replace professional clinical judgement | Pending | |

## 10. Software Testing Evidence

Current local software test results:

| Test module | Result |
|---|---|
| Adult IITT input validation | 5 passed |
| Adult IITT rules service | 6 passed |
| Triage engine interface | 4 passed |
| Missing information service | 5 passed |
| Explanation service | 3 passed |
| Combined test execution | 23 passed |

Additional verification:

- Python service compilation: Passed
- Git whitespace check: Passed
- Supabase-dependent tests: Not verified because local credentials are unavailable.

These results demonstrate software test execution only. They do not establish clinical accuracy or approval.

## 11. Supervisor Feedback and Corrections

Corrections required:

1. ______________________________________
2. ______________________________________
3. ______________________________________
4. ______________________________________
5. ______________________________________

Additional recommendations:

________________________________________________

________________________________________________

## 12. Review Decision

Select the applicable outcome:

- [ ] Approved for continued development.
- [ ] Approved with specified corrections.
- [ ] Further clinical research required.
- [ ] Not approved for automated classification.
- [ ] Approved for controlled clinical validation, subject to institutional authorization.

Approval to enable automated classification must be explicitly documented and must cover the specific protocol version and rules reviewed.

## 13. Supervisor Details

- Supervisor name: __________________________
- Designation: ______________________________
- Department: ______________________________
- Institution: ______________________________
- Review date: ______________________________
- Signature: ________________________________

## 14. Final Project Safety Statement

IntelliTriage is designed to support clinical decision-making and does not replace qualified healthcare professionals.

Automated clinical classification remains disabled until the applicable clinical criteria have been verified, reviewed and formally approved.
