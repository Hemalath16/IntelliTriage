
from datetime import date, datetime


def calculate_age(date_of_birth):
    """Calculate age from a date of birth."""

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
    Checks required assessment information.

    This service identifies missing information only.
    It does not perform clinical diagnosis or urgency classification.
    """

    missing = []

    # 1. Validate patient information
    if not isinstance(patient, dict):
        patient = {}

    age = patient.get("age")

    if is_missing(age):
        age = calculate_age(patient.get("date_of_birth"))

    if age is None:
        missing.append("Age")
    else:
        try:
            age_value = float(age)

            if (
                not age_value.is_integer()
                or age_value < 12
                or age_value > 120
            ):
                missing.append("Age")
        except (ValueError, TypeError):
            missing.append("Age")

    if is_missing(patient.get("gender")):
        missing.append("Sex")

    # 2. Validate symptoms
    if not isinstance(symptoms, list) or not symptoms:
        missing.append("Main symptoms")
    else:
        valid_symptoms = [
            item for item in symptoms
            if isinstance(item, dict)
            and not is_missing(item.get("symptom_name"))
        ]

        if not valid_symptoms:
            missing.append("Main symptoms")
        elif not any(
            not is_missing(item.get("duration"))
            for item in valid_symptoms
        ):
            missing.append("Symptom duration")

    # 3. Validate vital signs
    if not isinstance(vital_signs, dict):
        vital_signs = {}

    required_vitals = {
    "temperature": "Temperature",
    "heart_rate": "Heart rate",
    "respiratory_rate": "Respiratory rate",
    "systolic_bp": "Blood pressure",
    "diastolic_bp": "Blood pressure",
    "oxygen_saturation": "Oxygen saturation",
    "avpu": "AVPU"
}

    for field, label in required_vitals.items():
        if is_missing(vital_signs.get(field)):
            if label not in missing:
                missing.append(label)

    # 4. Prepare result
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
