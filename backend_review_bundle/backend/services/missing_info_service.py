
from datetime import date


def calculate_age(date_of_birth):
    """Calculate age from date of birth."""

    if not date_of_birth:
        return None

    try:
        if isinstance(date_of_birth, date):
            birth_date = date_of_birth
        else:
            birth_date = date.fromisoformat(
                str(date_of_birth).strip()[:10]
            )

        today = date.today()

        if birth_date > today:
            return None

        age = today.year - birth_date.year

        if (today.month, today.day) < (
            birth_date.month,
            birth_date.day
        ):
            age -= 1

        return age

    except (ValueError, TypeError):
        return None


def is_missing(value):
    """Check whether a required value is absent."""

    return value is None or (
        isinstance(value, str) and not value.strip()
    )


def check_missing_information(patient, symptoms, vital_signs):
    """
    Check assessment completeness.

    This service checks information availability only.
    It does not diagnose or classify clinical urgency.
    """

    missing = []

    if not isinstance(patient, dict):
        patient = {}

    # 1. Patient age
    age = patient.get("age")

    if is_missing(age):
        age = calculate_age(patient.get("date_of_birth"))

    if age is None:
        missing.append("Age")
    else:
        try:
            age_value = float(age)

            if not age_value.is_integer() or age_value < 12:
                missing.append("Age")

        except (ValueError, TypeError):
            missing.append("Age")

    # 2. Patient sex/gender information
    if (
        is_missing(patient.get("gender"))
        and is_missing(patient.get("sex"))
    ):
        missing.append("Sex")

    # 3. Symptoms
    if not isinstance(symptoms, list) or not symptoms:
        missing.append("Main symptoms")
    else:
        valid_symptoms = [
            item for item in symptoms
            if isinstance(item, dict)
            and isinstance(item.get("symptom_name"), str)
            and not is_missing(item.get("symptom_name"))
        ]

        if not valid_symptoms:
            missing.append("Main symptoms")

    # 4. Vital signs
    if not isinstance(vital_signs, dict):
        vital_signs = {}

    required_vitals = {
        "temperature": "Temperature",
        "heart_rate": "Heart rate",
        "respiratory_rate": "Respiratory rate",
        "oxygen_saturation": "Oxygen saturation",
        "avpu": "AVPU"
    }

    for field, label in required_vitals.items():
        if is_missing(vital_signs.get(field)):
            missing.append(label)

    # 5. Blood pressure is additionally required for
    # confirmed pregnancy-related assessment.
    pregnancy_status = patient.get("pregnancy_status")

    if (
        isinstance(pregnancy_status, str)
        and pregnancy_status.upper() == "PREGNANT"
    ):
        if is_missing(vital_signs.get("systolic_bp")):
            missing.append("Systolic blood pressure")

        if is_missing(vital_signs.get("diastolic_bp")):
            missing.append("Diastolic blood pressure")

    # 6. Result
    is_complete = len(missing) == 0

    return {
        "is_complete": is_complete,
        "missing_information": missing,
        "message": (
            "Required assessment information is available."
            if is_complete
            else "Additional patient information is required."
        )
    }
