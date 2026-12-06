
# WHO IITT Adult Clinical Rule Mapping

## 1. Protocol information

- Protocol: WHO Interagency Integrated Triage Tool (IITT)
- Patient age: 12 years and above
- Status: Draft - clinical supervisor approval pending
- Source: Official WHO adult IITT tool and reference card

## 2. Classification sequence

The evaluation must follow this order:

1. Check all RED criteria.
2. If no RED criteria, check all YELLOW criteria.
3. If neither RED nor YELLOW applies, check high-risk vital signs.
4. GREEN is considered only when no RED or YELLOW criteria and no high-risk vital signs or additional clinical concerns are present.
5. Any high-risk vital signs or clinical concern requires up-triage or immediate review by a supervising clinician.

## 3. RED criteria

Check the following categories:

### General
- Unresponsive.

### Airway and breathing
- Stridor.
- Respiratory distress or central cyanosis.

### Circulation
- Capillary refill greater than 3 seconds.
- Weak and fast pulse.
- Heavy bleeding.
- Heart rate below 50 or above 150.

### Disability
- Active convulsions.
- Any two of: altered mental status, stiff neck, hypothermia or fever, headache.
- Hypoglycaemia.

### Other
- High-risk trauma.
- Poisoning, ingestion or dangerous chemical exposure.
- Threatened limb.
- Snake bite.
- Acute chest or abdominal pain in patients older than 50.
- ECG with acute ischaemia, if performed.
- Violent or aggressive behaviour.

### Pregnancy
For pregnant patients, check:
- Heavy bleeding.
- Severe abdominal pain.
- Seizures or altered mental status.
- Severe headache.
- Visual changes.
- Systolic BP at least 160 or diastolic BP at least 110.
- Active labour.
- Trauma.

## 4. YELLOW criteria

### Airway and breathing
- Any swelling or mass of the mouth, throat or neck.
- Wheezing without RED criteria.

### Circulation
- Vomits everything or ongoing diarrhoea.
- Unable to feed or drink.
- Severe pallor without RED criteria.
- Ongoing bleeding without RED criteria.
- Recent fainting.

### Disability
- Altered mental status or agitation without RED criteria.
- Acute general weakness.
- Acute focal neurological complaint.
- Acute visual disturbance.
- Severe pain without RED criteria.

### Other
- New rash worsening over hours or peeling.
- Visible acute limb deformity.
- Open fracture.
- Suspected dislocation.
- Other trauma or burns without RED criteria.
- Known diagnosis requiring urgent surgical intervention.
- Sexual assault.
- Acute testicular or scrotal pain or priapism.
- Unable to pass urine.
- Exposure requiring time-sensitive prophylaxis.
- Pregnancy referred for complications.

## 5. High-risk vital signs

| Parameter | WHO high-risk criterion |
|---|---|
| Heart rate | Below 60 or above 130 |
| Respiratory rate | Below 10 or above 30 |
| Temperature | Below 36°C or above 39°C |
| Oxygen saturation | Below 92% |
| AVPU | Any value other than A |

High-risk vital signs require up-triage or immediate review by a supervising clinician.

## 6. Technical mapping

| WHO category | Existing system urgency |
|---|---|
| RED | Emergency |
| YELLOW | Urgent |
| GREEN | Routine |

The WHO category must also be retained in the triage result.

## 7. Important reference-card requirements

The implementation must also account for the WHO reference-card definitions of:
- High-risk trauma.
- Major burns.
- Threatened limb.
- Adult respiratory distress.
- High-risk ingestion and exposure.

These definitions must be checked before implementing the related automated rules.

## 8. Clinical safety requirements

- Do not assign GREEN when required observations are missing.
- Do not ignore a RED criterion because another criterion is absent.
- Evaluate RED before YELLOW.
- High-risk vital signs must trigger clinician review or up-triage.
- Missing or invalid information must be clearly reported.
- Do not invent clinical criteria.
- All automated rules require clinical supervisor review and approval.
- The system supports clinical decisions and does not replace a clinician.

## 9. Approval status

- WHO source reviewed: Yes
- Clinical supervisor approval: Pending
- Automated classification enabled: No
- Testing with approved clinical cases: Pending
