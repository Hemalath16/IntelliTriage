# Adult IITT Draft Decision Coverage Audit

This is a software audit of the existing draft mapping, based on the project’s Adult IITT input requirements, observation checklist, rule mapping, traceability document, test matrix, and the existing adult poster/reference-card mappings. It is not clinical validation. `CLASSIFICATION_ENABLED` remains `False`; all categories returned through this adapter remain provisional and approval status remains pending.

## Decision and candidate inventory

Rule and category counts are based on unique rule IDs in the implementation, including the five reference-card groups.

| Rule ID | Category | Implemented condition and implementation location | Positive | Negative / UNKNOWN / NOT_ASSESSED / absent | Missing context / precedence test |
|---|---|---|---|---|---|
| RED-GEN-001 | RED | `unresponsive` YES; `adult_iitt_rules_service._get_red_observation_matches` | Pass | Pass | Pass, parametric candidate preservation |
| RED-AB-001 | RED | `stridor` YES; same evaluator | Pass | Pass | Pass |
| RED-AB-002 | RED | `respiratory_distress` YES; same evaluator | Pass | Pass | Pass |
| RED-AB-003 | RED | `central_cyanosis` YES; same evaluator | Pass | Pass | Pass |
| RED-CIR-001 | RED | `weak_fast_pulse` YES; same evaluator | Pass | Pass | Pass |
| RED-CIR-002 | RED | `heavy_bleeding` YES; same evaluator | Pass | Pass | Pass |
| RED-CIR-003 | RED | Numeric capillary refill >3 seconds; status/value conflicts unresolved | Pass | Pass | Pass; now included in GREEN completeness |
| RED-CIR-004 | RED | Heart rate <50 or >150; measurement evaluator | Pass | Pass | Pass; separate high-risk boundary matrix |
| RED-DIS-001 | RED | `active_convulsions` YES; observation evaluator | Pass | Pass | Pass |
| RED-DIS-002 | RED | At least two of altered mental status, stiff neck, hypothermia/fever, headache | Pass | Pass | Pass; existing one-versus-two test |
| RED-DIS-003 | RED | `hypoglycaemia` YES; observation evaluator | Pass | Pass | Pass |
| RED-OTH-001 | RED | `high_risk_trauma` YES; observation evaluator | Pass | Pass | Pass |
| RED-OTH-002 | RED | Poisoning/ingestion/dangerous chemical exposure YES | Pass | Pass | Pass |
| RED-OTH-003 | RED | `threatened_limb` YES; observation evaluator | Pass | Pass | Pass |
| RED-OTH-004 | RED | `snake_bite` YES; observation evaluator | Pass | Pass | Pass |
| RED-OTH-005A | RED | Acute chest pain with age strictly >50 | Pass | Pass | Pass; age 50/51 boundary |
| RED-OTH-005B | RED | Acute abdominal pain with age strictly >50 | Pass | Pass | Pass; age 50/51 boundary |
| RED-OTH-006 | RED | `ecg_acute_ischaemia` YES; observation evaluator | Pass | Pass | Pass; semantics blocked, see below |
| RED-OTH-007 | RED | `violent_or_aggressive` YES; observation evaluator | Pass | Pass | Pass |
| RED-PREG-001 | RED | Pregnant + heavy bleeding YES | Pass | Pass | Pass; pregnancy applicability checked |
| RED-PREG-002 | RED | Pregnant + severe abdominal pain YES | Pass | Pass | Pass |
| RED-PREG-003 | RED | Pregnant + seizures/altered mental status YES | Pass | Pass | Pass |
| RED-PREG-004 | RED | Pregnant + severe headache YES | Pass | Pass | Pass |
| RED-PREG-005 | RED | Pregnant + visual changes YES | Pass | Pass | Pass |
| RED-PREG-006 | RED | Pregnant + active labour YES | Pass | Pass | Pass |
| RED-PREG-007 | RED | Pregnant + trauma YES | Pass | Pass | Pass |
| RED-PREG-008 | RED | Pregnant + SBP ≥160 mmHg | Pass | Pass | Pass; 159/160 boundary |
| RED-PREG-009 | RED | Pregnant + DBP ≥110 mmHg | Pass | Pass | Pass; 109/110 boundary |
| REF-RED-TRAUMA-001 | RED | Reference-card trauma group candidate | Pass | Pass | Pass; candidate retained with incomplete context |
| REF-RED-BURNS-001 | RED | Reference-card major-burn candidate conditions | Pass | Pass | Pass; BSA 15/16 and depth review tested |
| REF-RED-LIMB-001 | RED | Pulseless limb or painful limb plus associated finding | Pass | Pass | Pass; associated unknown findings tested |
| REF-RED-RESP-001 | RED | Reference-card respiratory distress signs | Pass | Pass | Pass; parent conflict tested |
| REF-RED-EXPOSURE-001 | RED | Clinician-recorded high-risk exposure assessment | Pass | Pass | Pass; substance alone does not match |
| YELLOW-AB-001 | YELLOW | Mouth/throat/neck swelling or mass | Pass | Pass | Pass; spelling/name is `mouth_throat_neck_swelling` |
| YELLOW-AB-002 | YELLOW | Wheezing without a RED candidate | Pass | Pass | Pass |
| YELLOW-CIR-001 | YELLOW | Vomits everything | Pass | Pass | Pass |
| YELLOW-CIR-002 | YELLOW | Ongoing diarrhoea | Pass | Pass | Pass |
| YELLOW-CIR-003 | YELLOW | Unable to feed or drink | Pass | Pass | Pass |
| YELLOW-CIR-004 | YELLOW | Severe pallor without RED | Pass | Pass | Pass |
| YELLOW-CIR-005 | YELLOW | Ongoing bleeding without RED | Pass | Pass | Pass |
| YELLOW-CIR-006 | YELLOW | Recent fainting | Pass | Pass | Pass |
| YELLOW-DIS-001 | YELLOW | Altered mental status/agitation without RED | Pass | Pass | Pass |
| YELLOW-DIS-002 | YELLOW | Acute general weakness | Pass | Pass | Pass |
| YELLOW-DIS-003 | YELLOW | Acute focal neurological complaint | Pass | Pass | Pass |
| YELLOW-DIS-004 | YELLOW | Acute visual disturbance | Pass | Pass | Pass |
| YELLOW-DIS-005 | YELLOW | Severe pain without RED | Pass | Pass | Pass |
| YELLOW-OTH-001 | YELLOW | New worsening/peeling rash | Pass | Pass | Pass |
| YELLOW-OTH-002 | YELLOW | Visible acute limb deformity | Pass | Pass | Pass |
| YELLOW-OTH-003 | YELLOW | Open fracture | Pass | Pass | Pass |
| YELLOW-OTH-004 | YELLOW | Suspected dislocation | Pass | Pass | Pass |
| YELLOW-OTH-005 | YELLOW | Other trauma/burns without RED | Pass | Pass | Pass |
| YELLOW-OTH-006 | YELLOW | Known urgent surgical diagnosis | Pass | Pass | Pass |
| YELLOW-OTH-007 | YELLOW | Sexual assault | Pass | Pass | Pass |
| YELLOW-OTH-008 | YELLOW | Acute testicular/scrotal pain or priapism | Pass | Pass | Pass |
| YELLOW-OTH-009 | YELLOW | Unable to pass urine | Pass | Pass | Pass |
| YELLOW-OTH-010 | YELLOW | Exposure requiring time-sensitive prophylaxis | Pass | Pass | Pass |
| YELLOW-OTH-011 | YELLOW | Pregnancy referred for complications; applicable only when pregnant | Pass | Pass | Pass; nonpregnant does not require or match it |

For the direct observation maps and pregnancy-specific RED map, a parameterized matrix now checks YES, NO, UNKNOWN, NOT_ASSESSED, absent observation, and preservation under incomplete assessment context. Derived RED conditions have dedicated boundary/combination cases. The five reference-card groups have a parameterized positive, negative, UNKNOWN, NOT_ASSESSED and absent case; their detailed multi-observation semantics are also tested in `test_adult_iitt_reference_card.py`.

## GREEN eligibility

GREEN is a composite eligibility outcome, not a standalone rule ID. The current gate requires all of these:

| Condition | Coverage |
|---|---|
| Patient is within adult IITT range (age ≥12) and age is valid | Existing input-validation tests; `age` required by provisional gate |
| Pregnancy applicability is known (`PREGNANT`, `NOT_PREGNANT`, `NOT_APPLICABLE`) | New provisional completeness tests |
| All applicable RED observation criteria are explicitly YES/NO; capillary refill is included; pregnancy and >50 criteria are conditional | New GREEN/conditional completeness tests |
| Required core vital signs and AVPU are present and valid; pregnancy BP is present | New missing vital and pregnant BP tests plus existing input validation |
| No positive RED/YELLOW, high-risk vital, unresolved criterion or unresolved context | Existing and expanded provisional gate tests |
| All applicable YELLOW exclusions are assessed if no YELLOW candidate exists; unrelated incomplete YELLOW criteria do not suppress an already supported YELLOW result | New YELLOW precedence test |

## Precedence and data behaviour

The documented order remains RED, then YELLOW only when no RED candidate exists, then high-risk vital signs, then GREEN eligibility. A matched RED candidate is preserved even when unrelated context is incomplete. A YELLOW candidate remains in `matched_criteria` and `matched_rule_ids` when unresolved RED exclusions force `REVIEW_REQUIRED`. HIGH-risk vitals do not create a direct RED/YELLOW category. Missing/UNKNOWN/NOT_ASSESSED do not become negative. Every output remains provisional and `classification_enabled` remains false.

The checked-in mapping does **not** map swelling to `YELLOW-CIR-001`: `mouth_throat_neck_swelling` maps to `YELLOW-AB-001`; `YELLOW-CIR-001` maps to `vomits_everything`. A live response claiming the former ID for swelling would be stale or inconsistent with this source mapping.

## Remaining protocol ambiguity

The source says ECG acute ischaemia applies “if performed,” but the current input contract has only `ecg_acute_ischaemia` status and no separate “ECG performed” state. To avoid treating an unperformed ECG as a negative finding, GREEN currently requires the ECG criterion to be explicitly assessed. Clinical supervisors should clarify how “not performed” is represented before this can be relaxed. No criteria or thresholds were changed.

The entire ruleset remains a draft. These software fixtures are not clinical evidence and do not establish protocol approval, clinical validity, sensitivity, specificity, or deployment readiness.

## Saved-record and integration verification limits

- Saved observations are queried with both `visit_id` and `assessment_id`; the selected visit is checked against the patient, and the trace path checks the assessment-session patient/visit association before service-role insertion.
- The existing symptom and vital-sign writers/reads are visit-scoped. Symptoms are loaded for the selected visit; the latest vital record is loaded for that visit. Those records do not carry `assessment_id` through the existing contract, so exact same-visit session isolation for symptoms and vitals cannot be verified or implemented in this triage-only change. This is a data-model integration dependency; no other module or table was changed.
- Service-role trace insertion, RLS, RPC behavior, append-only enforcement, and whether the migration has been applied are **NOT VERIFIED** against Supabase. This shell had no Supabase environment variables and no `psql`; automated database responses were mocked.
- Live authenticated React/browser behavior is **NOT VERIFIED**. The available browser tab showed the Flask root health JSON, not the authenticated assessment page. Frontend coverage is from rendered API-shape tests, the saved-record workflow tests, lint, and production build.
