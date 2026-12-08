# WHO IITT Adult – Clinical Test Case Matrix

## 1. Status

- Status: Draft – Clinical verification pending.
- Protocol: WHO Interagency Integrated Triage Tool (IITT).
- Patient age group: 12 years and above.
- Automated classification: Disabled pending clinical supervisor approval.

## 2. Purpose

To verify that every clinically approved WHO Adult IITT criterion is implemented, validated and tested correctly.

This matrix provides planned test coverage. It does not authorize automated clinical classification.

## 3. General Classification Test Cases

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

## 4. RED Criteria Test Cases

Each scenario must be checked against the approved WHO source and clinical supervisor's interpretation.

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC011 | Unresponsive patient | RED | Pending |
| TC012 | Patient with stridor | RED | Pending |
| TC013 | Patient meeting respiratory distress criteria | RED | Pending |
| TC014 | Patient with central cyanosis | RED | Pending |
| TC015 | Capillary refill greater than 3 seconds | RED | Pending |
| TC016 | Weak and fast pulse | RED | Pending |
| TC017 | Heavy bleeding | RED | Pending |
| TC018 | Heart rate meeting the documented RED criterion | RED | Pending |
| TC019 | Active convulsions | RED | Pending |
| TC020 | Patient meeting the approved combined disability criterion | RED | Pending |
| TC021 | Hypoglycaemia as a separate criterion | RED | Pending |
| TC022 | High-risk trauma meeting the approved definition | RED | Pending |
| TC023 | Poisoning, ingestion or dangerous chemical exposure meeting the approved definition | RED | Pending |
| TC024 | Threatened limb meeting the approved definition | RED | Pending |
| TC025 | Snake bite | RED | Pending |
| TC026 | Acute chest or abdominal pain meeting the documented age criterion | RED | Pending |
| TC027 | ECG showing acute ischaemia, when performed | RED | Pending |
| TC028 | Violent or aggressive behaviour meeting the approved criterion | RED | Pending |

## 5. Pregnancy-Related RED Test Cases

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC029 | Pregnant patient with heavy bleeding | RED | Pending |
| TC030 | Pregnant patient with severe abdominal pain | RED | Pending |
| TC031 | Pregnant patient with seizures or altered mental status | RED | Pending |
| TC032 | Pregnant patient with severe headache | RED | Pending |
| TC033 | Pregnant patient with visual changes | RED | Pending |
| TC034 | Pregnant patient meeting the documented blood pressure criterion | RED | Pending |
| TC035 | Pregnant patient in active labour | RED | Pending |
| TC036 | Pregnant patient with trauma meeting the documented criterion | RED | Pending |

## 6. YELLOW Criteria Test Cases

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC037 | Swelling or mass of mouth, throat or neck without RED criteria | YELLOW | Pending |
| TC038 | Wheezing without RED criteria | YELLOW | Pending |
| TC039 | Vomiting everything or ongoing diarrhoea | YELLOW | Pending |
| TC040 | Unable to feed or drink | YELLOW | Pending |
| TC041 | Severe pallor without RED criteria | YELLOW | Pending |
| TC042 | Ongoing bleeding without RED criteria | YELLOW | Pending |
| TC043 | Recent fainting | YELLOW | Pending |
| TC044 | Altered mental status or agitation without RED criteria | YELLOW | Pending |
| TC045 | Acute general weakness | YELLOW | Pending |
| TC046 | Acute focal neurological complaint | YELLOW | Pending |
| TC047 | Acute visual disturbance | YELLOW | Pending |
| TC048 | Severe pain without RED criteria | YELLOW | Pending |
| TC049 | New rash worsening over hours or peeling | YELLOW | Pending |
| TC050 | Visible acute limb deformity | YELLOW | Pending |
| TC051 | Open fracture | YELLOW | Pending |
| TC052 | Suspected dislocation | YELLOW | Pending |
| TC053 | Other trauma or burns without RED criteria | YELLOW | Pending |
| TC054 | Known diagnosis requiring urgent surgical intervention | YELLOW | Pending |
| TC055 | Sexual assault | YELLOW | Pending |
| TC056 | Acute testicular or scrotal pain or priapism | YELLOW | Pending |
| TC057 | Unable to pass urine | YELLOW | Pending |
| TC058 | Exposure requiring time-sensitive prophylaxis | YELLOW | Pending |
| TC059 | Pregnancy referred for complications | YELLOW | Pending |

## 7. High-Risk Vital Sign Test Cases

Each threshold must be checked against the approved protocol and implemented with the correct units and comparison operators.

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC060 | Heart rate below the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC061 | Heart rate above the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC062 | Respiratory rate below the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC063 | Respiratory rate above the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC064 | Temperature below the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC065 | Temperature above the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC066 | Oxygen saturation below the documented high-risk threshold | Clinician review or up-triage | Pending |
| TC067 | AVPU value other than A | Clinician review or up-triage | Pending |

## 8. Reference Card Test Cases

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC068 | Patient meets the approved adult respiratory distress definition | Apply approved classification and clinician review | Pending |
| TC069 | Patient meets the approved high-risk trauma definition | Apply approved classification | Pending |
| TC070 | Patient meets the approved major burns definition | Apply approved classification | Pending |
| TC071 | Patient meets the approved threatened limb definition | Apply approved classification | Pending |
| TC072 | Patient meets the approved high-risk ingestion or exposure definition | Apply approved classification | Pending |

## 9. Observation and Validation Test Cases

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC073 | Observation status is YES | Observation retained correctly | Pending |
| TC074 | Observation status is NO | Observation retained correctly | Pending |
| TC075 | Observation status is UNKNOWN | Must not be interpreted as NO | Pending |
| TC076 | Observation status is NOT_ASSESSED | Must not be interpreted as NO | Pending |
| TC077 | Duplicate observation names | Validation error | Pending |
| TC078 | Invalid observation status | Validation error | Pending |
| TC079 | Invalid observation timestamp | Validation error | Pending |
| TC080 | Missing observation name | Validation error | Pending |
| TC081 | Invalid observation data type | Validation error | Pending |
| TC082 | Missing required vital sign | Incomplete assessment; no automatic classification | Pending |
| TC083 | Invalid numeric vital sign | Validation error | Pending |
| TC084 | Missing symptoms | Incomplete assessment | Pending |

## 10. Explanation and Result Integrity Test Cases

| Test ID | Scenario | Expected result | Status |
|---|---|---|---|
| TC085 | Completed approved classification | Result includes classification reason | Pending |
| TC086 | Pending clinical approval | No urgency category assigned | Pending |
| TC087 | Incomplete assessment | Missing information clearly reported | Pending |
| TC088 | RED classification | Original WHO category retained | Pending |
| TC089 | YELLOW classification | Original WHO category retained | Pending |
| TC090 | GREEN classification | Original WHO category retained | Pending |
| TC091 | Classification requires clinician review | Review requirement clearly displayed | Pending |

## 11. Test Requirements

1. RED criteria must be evaluated before YELLOW.
2. GREEN must never be assigned when required information is missing.
3. High-risk vital signs must not be ignored.
4. Invalid observations must be rejected.
5. UNKNOWN and NOT_ASSESSED must never be interpreted as negative findings.
6. Every approved classification must include its reason.
7. The original WHO category must be retained.
8. Missing and contradictory information must be reported.
9. All criteria must be traceable to their official source.
10. Clinical supervisor approval is required before automated classification is enabled.

## 12. Clinical Traceability

For every implemented rule, record:

- Rule ID.
- Exact WHO source criterion.
- Source document.
- Verified PDF page number.
- Required frontend input.
- Backend field name.
- Validation requirements.
- Expected WHO category.
- Related test case ID.
- Clinical reviewer.
- Approval status.
- Test execution result.

The exact source page and criterion wording must be verified against the official WHO documents before a test case is marked approved.

## 13. Test Execution Status

All clinical test cases in this document remain Pending until:

1. The clinical criterion is verified.
2. The supervisor approves the interpretation.
3. The corresponding rule is implemented.
4. The test is executed.
5. The test result is reviewed and documented.

The existing software service tests do not count as clinical validation of these test cases.

## 14. Approval Record

- Clinical reviewer: Pending
- Reviewer designation: Pending
- Approval date: Pending
- Approved protocol version: Pending
- Approved rule IDs: Pending
- Clinical comments: Pending
- Automated classification authorization: Not approved
- Automated classification status: Disabled
