
def generate_assessment_explanation(
    patient,
    symptoms,
    vital_signs,
    missing_information,
    evaluation_status
):
    """
    Generates a transparent explanation of collected assessment data.

    This service does not diagnose patients, assign urgency,
    or invent clinical interpretations.
    """

    if not isinstance(patient, dict):
        patient = {}

    if not isinstance(symptoms, list):
        symptoms = []

    if not isinstance(vital_signs, dict):
        vital_signs = {}

    if not isinstance(missing_information, list):
        missing_information = []

    # 1. Collect unique symptom information
    symptom_details = []
    seen_symptoms = set()

    for symptom in symptoms:

        if not isinstance(symptom, dict):
            continue

        symptom_name = symptom.get("symptom_name")

        if not isinstance(symptom_name, str) or not symptom_name.strip():
            continue

        normalized_name = " ".join(
            symptom_name.strip().casefold().split()
        )

        if normalized_name in seen_symptoms:
            continue

        seen_symptoms.add(normalized_name)

        symptom_details.append({
            "symptom": symptom_name.strip(),
            "duration": symptom.get("duration"),
            "description": symptom.get("description"),
            "severity": symptom.get("severity")
        })

    # 2. Collect available vital signs
    vital_fields = [
        "temperature",
        "heart_rate",
        "respiratory_rate",
        "systolic_bp",
        "diastolic_bp",
        "oxygen_saturation",
        "avpu"
    ]
    recorded_vitals = {}

    for field in vital_fields:
        value = vital_signs.get(field)

        if value is not None:
            recorded_vitals[field] = value

    # 3. Prepare patient information
    patient_details = {
        "date_of_birth": patient.get("date_of_birth"),
        "gender": patient.get("gender")
    }

    if patient.get("age") is not None:
        patient_details["age"] = patient.get("age")

    # 4. Prepare assessment status explanation
    if evaluation_status == "awaiting_clinical_rules":
        summary = (
            "Assessment information was collected successfully. "
            "Clinical urgency classification is pending approved rules."
        )

        rule_explanation = (
            "No approved clinical triage rules have been evaluated. "
            "No urgency prediction has been generated."
        )

    elif evaluation_status == "incomplete":
        summary = (
            "The assessment is incomplete. "
            "Additional patient information is required."
        )

        rule_explanation = (
            "Clinical evaluation was not completed because "
            "the assessment information is incomplete or invalid."
        )

    elif evaluation_status == "completed":
        summary = (
            "The assessment engine reports that evaluation is completed. "
            "The clinical explanation must be supplied by the approved "
            "clinical rules or model that performed the evaluation."
        )

        rule_explanation = (
            "This service reports assessment information only. "
            "It does not independently generate clinical reasoning."
        )

    else:
        summary = "Assessment status requires clinical review."

        rule_explanation = (
            "The assessment status is not recognised by this service."
        )

    # 5. Return structured explanation
    return {
        "assessment_status": evaluation_status,
        "summary": summary,
        "patient_information": patient_details,
        "recorded_symptoms": symptom_details,
        "recorded_vital_signs": recorded_vitals,
        "missing_information": missing_information,
        "clinical_rule_explanation": rule_explanation,
        "information_summary": {
            "symptom_count": len(symptom_details),
            "available_vital_sign_count": len(recorded_vitals),
            "missing_information_count": len(missing_information)
        }
    }
