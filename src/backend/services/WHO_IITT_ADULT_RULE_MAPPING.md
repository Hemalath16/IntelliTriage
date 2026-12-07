
# WHO Adult IITT Clinical Rule Mapping

## 1. Scope

- Protocol: WHO Interagency Integrated Triage Tool (IITT)
- Population: Adults and older children aged 12 years and above
- Triage categories: RED, YELLOW, GREEN
- Intended setting: Facility-based emergency unit triage
- Status: Provisional mapping pending clinical supervisor approval

## 2. RED – High Acuity

Check for any of the following:

### Airway and Breathing
- Unresponsive
- Stridor
- Respiratory distress or central cyanosis

### Circulation
- Capillary refill greater than 3 seconds
- Weak and fast pulse
- Heavy bleeding
- Heart rate below 50 or above 150

### Disability
- Active convulsions
- Any two of:
  - Altered mental status
  - Stiff neck
  - Hypoglycaemia
  - Hypothermia or fever
  - Headache

### Other
- High-risk trauma
- Poisoning, ingestion or dangerous chemical exposure
- Threatened limb
- Snake bite
- Acute chest or abdominal pain in patients older than 50
- ECG showing acute ischaemia, if performed
- Violent or aggressive behaviour

### Pregnancy
Any of:
- Heavy bleeding
- Severe abdominal pain
- Seizures or altered mental status
- Severe headache
- Visual changes
- SBP >= 160 or DBP >= 110
- Active labour
- Trauma

Outcome: Immediate transfer to high-acuity resuscitation area.

## 3. YELLOW – Moderate Acuity

Check only when no RED criteria are present.

### Airway and Breathing
- Any swelling or mass of the mouth, throat or neck
- Wheezing without RED criteria

### Circulation
- Vomits everything or ongoing diarrhoea
- Unable to feed or drink
- Severe pallor without RED criteria
- Ongoing bleeding without RED criteria
- Recent fainting

### Disability
- Altered mental status or agitation without RED criteria
- Acute general weakness
- Acute focal neurological complaint
- Acute visual disturbance
- Severe pain without RED criteria

### Other
- New rash worsening over hours or peeling
- Visible acute limb deformity
- Open fracture
- Suspected dislocation
- Other trauma or burns without RED criteria
- Known diagnosis requiring urgent surgical intervention
- Sexual assault
- Acute testicular/scrotal pain or priapism
- Unable to pass urine
- Exposure requiring time-sensitive prophylaxis
- Pregnancy referred for complications

Outcome: Move to clinical treatment area.

## 4. HIGH-RISK VITAL SIGNS

Check when neither RED nor YELLOW criteria are present.

| Parameter | WHO high-risk threshold |
|---|---|
| Heart rate | Below 60 or above 130 |
| Respiratory rate | Below 10 or above 30 |
| Temperature | Below 36°C or above 39°C |
| Oxygen saturation | Below 92% |
| AVPU | Any response other than Alert |

Outcome: Up-triage or immediate review by supervising clinician.

Do not automatically classify this group as GREEN.

## 5. GREEN – Low Acuity

When:
- No RED criteria are identified.
- No YELLOW criteria are identified.
- No high-risk vital signs are identified.
- No additional clinical concern requiring escalation is present.

Outcome: Move to low-acuity or waiting area.

## 6. Existing System Mapping

| WHO category | Existing API urgency level |
|---|---|
| RED | Emergency |
| YELLOW | Urgent |
| GREEN | Routine |

This is a proposed technical compatibility mapping.
The original WHO category must also be retained in the assessment result.

## 7. Implementation Safeguards

- RED criteria must be checked before YELLOW.
- YELLOW must be checked before GREEN.
- High-risk vital signs require escalation or clinician review.
- Missing information must not be treated as a negative finding.
- Clinical concern must allow clinician escalation.
- Do not invent clinical thresholds.
- Do not automatically diagnose diseases.
- All rules require clinical supervisor review before clinical deployment.

## 8. Approval Status

Protocol source: WHO IITT Adult Tool and Reference Card.

Implementation status: Documentation and preliminary input validation.

Clinical approval: Pending.

Automated classification: Not yet approved for deployment.
