
# WHO IITT Adult – Clinical Test Case Matrix

## Status
Draft – Clinical verification pending.

## Purpose
To verify that each approved WHO adult IITT criterion is implemented and tested correctly.

## Test case matrix

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC001 | Patient meets an approved RED criterion | RED | Pending |
| TC002 | Patient meets an approved YELLOW criterion but no RED criterion | YELLOW | Pending |
| TC003 | Patient meets both RED and YELLOW criteria | RED | Pending |
| TC004 | Patient has no RED or YELLOW criteria and meets GREEN requirements | GREEN | Pending |
| TC005 | Required clinical observations are missing | No automatic classification; clinician review | Pending |
| TC006 | Vital signs meet an approved high-risk threshold | Up-triage or clinician review | Pending |
| TC007 | Invalid AVPU value | Validation error | Pending |
| TC008 | Patient is below the adult tool's minimum age | Validation error | Pending |
| TC009 | Patient has multiple symptoms | Evaluate all applicable criteria | Pending |
| TC010 | Clinical information is contradictory | Clinician review | Pending |

## Test requirements

1. RED criteria must be evaluated before YELLOW.
2. GREEN must never be assigned when required information is missing.
3. High-risk vital signs must not be ignored.
4. Invalid observations must be rejected.
5. Every classification must include its reason.
6. The original WHO category must be retained.
7. Clinical approval is required before automated classification is enabled.

## Clinical traceability

For every implemented rule, record:

- Rule ID
- Exact WHO source criterion
- Source document and page number
- Input fields required
- Expected category
- Test case ID
- Clinical reviewer
- Approval status

## Approval

Clinical reviewer: Pending

Approval date: Pending

Automated classification: Disabled pending approval
