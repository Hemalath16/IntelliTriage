
# IntelliTriage — Clinical Supervisor Review Checklist

## Purpose

This checklist records the clinical review required before Adult WHO IITT
rules can be considered for approved use.

IntelliTriage is a clinical decision-support system. It does not replace
a qualified healthcare professional.

## 1. Governing source

- [ ] Confirm the governing WHO Adult IITT document.
- [ ] Confirm its version and publication date.
- [ ] Review differences between the adult poster and reference card.
- [ ] Record the source references used for each clinical rule.

## 2. Adult IITT candidate rules

- [ ] Review all proposed RED candidate criteria.
- [ ] Review all proposed YELLOW candidate criteria.
- [ ] Review high-risk vital-sign criteria against the approved source.
- [ ] Review combined disability criteria.
- [ ] Review pregnancy-related criteria.
- [ ] Review trauma and burns criteria.
- [ ] Review threatened-limb criteria.
- [ ] Review respiratory-distress criteria.
- [ ] Review ingestion and exposure criteria.
- [ ] Resolve documented source discrepancies.

## 3. Observation contract

- [ ] Confirm canonical observation codes with the backend developer.
- [ ] Confirm YES, NO, NOT_ASSESSED and UNKNOWN statuses.
- [ ] Confirm numeric values and units are retained.
- [ ] Confirm recorded_at and recorded_by requirements.
- [ ] Confirm repeated observations and reassessment behaviour.
- [ ] Confirm assessment_id and visit_id relationships.
- [ ] Confirm how conflicting observations are presented.
- [ ] Confirm missing observations are not treated as negative findings.

## 4. Nurse feedback workflow

- [ ] Confirm feedback is linked to the correct visit and assessment.
- [ ] Confirm feedback can identify missing or reassessed observations.
- [ ] Confirm feedback can identify candidate-rule concerns.
- [ ] Confirm feedback review and resolution are auditable.
- [ ] Confirm feedback does not automatically change triage classification.
- [ ] Confirm the authorized clinical review process.

## 5. Department and speciality mapping

- [ ] Review every proposed clinical presentation mapping.
- [ ] Verify source and protocol version.
- [ ] Verify reviewer identity and authority through the approved workflow.
- [ ] Review duplicate or incomplete mappings.
- [ ] Confirm that unknown presentations return no recommendation.

## 6. Testing and release evidence

- [ ] Review RED candidate test scenarios.
- [ ] Review YELLOW candidate test scenarios.
- [ ] Review high-risk vital-sign scenarios.
- [ ] Review trauma, burns and threatened-limb scenarios.
- [ ] Review pregnancy scenarios.
- [ ] Review missing, UNKNOWN and NOT_ASSESSED scenarios.
- [ ] Review conflicting and repeated observation scenarios.
- [ ] Review nurse feedback scenarios.
- [ ] Review department mapping scenarios.
- [ ] Record test execution evidence and unresolved failures.

## 7. Approval decision

Clinical supervisor:

Name: ______________________________

Role: _______________________________

Review date: _________________________

Decision:

- [ ] Approved for the next authorized validation stage
- [ ] Changes required
- [ ] Approval not granted

Comments:

____________________________________________________

____________________________________________________

Signature / authorized approval reference:

____________________________________________________

## Important

Completing this checklist does not itself enable automated classification
or authorize production deployment. Those actions require the project's
formal approval and release process.
