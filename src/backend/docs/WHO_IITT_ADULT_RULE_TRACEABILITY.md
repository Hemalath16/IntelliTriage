
# WHO Adult IITT – Clinical Rule Traceability

## 1. Protocol Information

- Protocol: WHO Interagency Integrated Triage Tool (IITT)
- Patient age group: 12 years and above
- Categories: RED, YELLOW, GREEN
- Status: Draft – Clinical supervisor approval pending
- Automated classification: Disabled
- Primary source: Official WHO Adult IITT
- Supporting source: Official WHO IITT Reference Card

## 2. Official Source References

### Source 1 – Adult IITT

- Document: Interagency Integrated Triage Tool: Age ≥ 12
- Organization: WHO, ICRC and MSF
- PDF page: 1
- URL: https://cdn.who.int/media/docs/default-source/integrated-health-services-%28ihs%29/csy/iitt/iitt_adult.pdf

### Source 2 – Reference Card

- Document: Interagency Integrated Triage: Reference Card
- Organization: WHO, ICRC and MSF
- PDF page: 1
- URL: https://cdn.who.int/media/docs/default-source/integrated-health-services-%28ihs%29/csy/iitt/iitt_reference-card09165e1c-0df5-472d-ab53-45506191a7bd.pdf

## 3. RED Criteria

Check RED criteria first.

### General
- Unresponsive.

### Airway and Breathing
- Stridor.
- Respiratory distress or central cyanosis.

### Circulation
- Capillary refill greater than 3 seconds.
- Weak and fast pulse.
- Heavy bleeding.
- Heart rate below 50 or above 150.

### Disability
- Active convulsions.
- Any two of:
  - Altered mental status.
  - Stiff neck.
  - Hypothermia or fever.
  - Headache.
- Hypoglycaemia as a separate RED criterion.

### Other
- High-risk trauma.
- Poisoning, ingestion or dangerous chemical exposure.
- Threatened limb.
- Snake bite.
- Acute chest or abdominal pain in patients older than 50.
- ECG with acute ischaemia, if performed.
- Violent or aggressive behaviour.

### Pregnancy

For pregnant patients, any of:
- Heavy bleeding.
- Severe abdominal pain.
- Seizures or altered mental status.
- Severe headache.
- Visual changes.
- Systolic BP ≥160 or diastolic BP ≥110.
- Active labour.
- Trauma.

## 4. YELLOW Criteria

Check YELLOW only when no RED criterion is identified.

### Airway and Breathing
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
- New rash worsening over hours or peeling, without RED criteria.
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

## 5. High-Risk Vital Signs

Check after RED and YELLOW criteria.

| Parameter | Adult high-risk criterion |
|---|---|
| Heart rate | Below 60 or above 130 |
| Respiratory rate | Below 10 or above 30 |
| Temperature | Below 36 °C or above 39 °C |
| Oxygen saturation | Below 92% |
| AVPU | Any value other than A |

Patients with high-risk vital signs or clinical concern require up-triage or immediate review by a supervising clinician.

High-risk vital signs must not automatically be treated as a GREEN result.

## 6. WHO Reference Card Definitions

### 6.1 Adult Respiratory Distress

The WHO reference card identifies:
- Very fast or very slow breathing.
- Inability to talk or walk unaided.
- Confused, sleepy or agitated.
- Accessory muscle use involving the neck, intercostal or abdominal muscles.

### 6.2 High-Risk Trauma

General trauma:
- Fall from twice the person's height.
- Penetrating trauma, excluding injuries distal to the knee or elbow when bleeding is controlled.
- Crush injury.
- Polytrauma involving multiple body areas.
- Patient with a bleeding disorder or taking anticoagulants.
- Pregnant patient.

Road traffic trauma:
- High-speed motor vehicle crash.
- Pedestrian or cyclist hit by a vehicle.
- Another person in the same vehicle died at the scene.
- Motor vehicle crash without a seatbelt.
- Trapped or thrown from a vehicle, including a motorcycle.

### 6.3 Major Burns

The WHO reference card specifies partial- or full-thickness burns involving:
- More than 15% body surface area.
- Circumferential burns or burns involving the face or neck.
- Inhalation injury.
- Any burn in a patient younger than 2 years or older than 70 years.

### 6.4 Threatened Limb

A limb is identified as threatened when it is:
- Pulseless; OR
- Painful with one or more of:
  - Pale appearance.
  - Weakness.
  - Numbness.
  - Massive swelling after trauma.

### 6.5 High-Risk Ingestion and Exposure

The WHO reference card warns that clinical signs alone may not identify all patients who need time-dependent intervention.

Patients with high-risk ingestion or exposure should initially be up-triaged to RED for early clinical assessment.

## 7. Classification Sequence

The documented WHO assessment sequence is:

1. Check RED criteria.
2. If no RED criterion is identified, check YELLOW criteria.
3. If neither RED nor YELLOW applies, check high-risk vital signs.
4. High-risk vital signs or clinical concern require up-triage or immediate supervising clinician review.
5. The low-acuity/waiting-area outcome is considered only when the relevant criteria have been assessed and no high-risk finding or additional clinical concern is present.

GREEN must never be assigned merely because information is missing.

## 8. Technical Mapping

The proposed IntelliTriage mapping is:

| WHO category | Proposed system urgency |
|---|---|
| RED | Emergency |
| YELLOW | Urgent |
| GREEN | Routine |

The original WHO category must be retained in the assessment result.

This mapping is a project proposal and requires clinical supervisor approval before production use.

## 9. Clinical Input and Test Traceability

For every implemented criterion, the development team must document:

- Unique rule ID.
- Exact WHO source criterion.
- Source document and PDF page.
- Required frontend input.
- Backend field name.
- Validation requirements.
- Expected WHO category.
- Related test case ID.
- Clinical reviewer.
- Approval status.

Exact frontend and backend field names must be confirmed against the integrated application. They must not be assumed from this document.

## 10. Implementation and Approval Status

| Area | Status |
|---|---|
| RED criteria | Source transcribed; review pending |
| YELLOW criteria | Source transcribed; review pending |
| High-risk vital signs | Source transcribed; review pending |
| Respiratory distress definition | Documented; review pending |
| High-risk trauma definition | Documented; review pending |
| Major burns definition | Documented; review pending |
| Threatened limb definition | Documented; review pending |
| High-risk ingestion and exposure | Documented; review pending |
| Automated classification | Disabled |
| Criterion-level test coverage | Pending |
| Clinical supervisor approval | Pending |

## 11. Clinical Safety Requirements

- RED criteria take priority over YELLOW criteria.
- Missing observations must never be interpreted as negative findings.
- GREEN must not be assigned when required observations are missing.
- High-risk vital signs must trigger clinician review or up-triage.
- Unverified criteria must not be automated.
- Invalid or contradictory clinical information must be clearly reported.
- Every clinical classification must have an auditable explanation.
- The original WHO category must be retained.
- All automated rules require clinical verification and supervisor approval.
- IntelliTriage supports clinical decisions and does not replace clinicians.

## 12. Clinical Approval Record

- Clinical reviewer: Pending
- Reviewer designation: Pending
- Approval date: Pending
- Approved protocol version: Pending
- Approved rule IDs: Pending
- Restrictions or comments: Pending
- Automated classification authorization: Not approved
