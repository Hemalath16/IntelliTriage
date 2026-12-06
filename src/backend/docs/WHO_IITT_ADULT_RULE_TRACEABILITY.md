
# WHO Adult IITT – Clinical Rule Traceability

## 1. Protocol Information

- Protocol: WHO Interagency Integrated Triage Tool (IITT)
- Patient age group: 12 years and above
- Categories: RED, YELLOW, GREEN
- Status: Draft – Clinical supervisor approval pending
- Source: Official WHO Adult IITT and Reference Card

## 2. RED Criteria

Check RED criteria first.

### Airway and Breathing
- Unresponsive
- Stridor
- Respiratory distress
- Central cyanosis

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
- Hypoglycaemia

### Other
- High-risk trauma
- Poisoning, ingestion or dangerous chemical exposure
- Threatened limb
- Snake bite
- Acute chest or abdominal pain in patients older than 50
- ECG with acute ischaemia, if performed
- Violent or aggressive behaviour

### Pregnancy
Any of:
- Heavy bleeding
- Severe abdominal pain
- Seizures or altered mental status
- Severe headache
- Visual changes
- Systolic BP >= 160 or diastolic BP >= 110
- Active labour
- Trauma

## 3. YELLOW Criteria

Check only when no RED criterion is identified.

### Airway and Breathing
- Swelling or mass of mouth, throat or neck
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

## 4. High-Risk Vital Signs

Check when no RED or YELLOW criterion is identified.

| Parameter | WHO high-risk threshold |
|---|---|
| Heart rate | Below 60 or above 130 |
| Respiratory rate | Below 10 or above 30 |
| Temperature | Below 36°C or above 39°C |
| Oxygen saturation | Below 92% |
| AVPU | Any value other than A |

High-risk vital signs or clinical concern require up-triage or immediate review by a supervising clinician.

## 5. Reference Card Items

The implementation must account for the WHO reference card definitions:

- Respiratory distress signs
- High-risk trauma criteria
- Major burns criteria
- Threatened limb criteria
- High-risk ingestion and exposure

These definitions must be verified before implementing their automated evaluation.

## 6. Implementation and Approval Status

| Area | Status |
|---|---|
| RED criteria | Source transcribed; review pending |
| YELLOW criteria | Source transcribed; review pending |
| High-risk vital signs | Source transcribed; review pending |
| Reference card definitions | Source checked; implementation review pending |
| Automated classification | Not implemented |
| Clinical supervisor approval | Pending |

## 7. Safety Requirements

- RED criteria take priority over all other categories.
- GREEN must not be assigned when required observations are missing.
- High-risk vital signs must trigger clinician review or up-triage.
- Unverified criteria must not be automated.
- The system supports clinical decisions and does not replace clinicians.
