
"""
Adult WHO IITT input validation.

Validates assessment completeness and data format.
Does not assign clinical urgency or diagnose.
"""

REQUIRED_VITALS = [
    "heart_rate",
    "respiratory_rate",
    "temperature",
    "oxygen_saturation",
    "systolic_bp",
    "diastolic_bp",
]

VALID_AVPU_VALUES = ["A", "V", "P", "U"]


def validate_adult_iitt_input(patient, symptoms, vital_signs):
    errors = []
    missing = []

    if not isinstance(patient, dict):
        return {
            "is_valid": False,
            "errors": ["Patient information must be an object."],
            "missing_information": [],
        }

    age = patient.get("age")

    try:
        numeric_age = float(age)

        if not numeric_age.is_integer():
            raise ValueError

        age = int(numeric_age)

        if age < 12 or age > 120:
            errors.append(
                "This assessment supports patients aged 12 years and above."
            )

    except (TypeError, ValueError):
        errors.append("A valid whole-number patient age is required.")

    if not isinstance(symptoms, list) or not symptoms:
        missing.append("Symptoms")
    elif not any(
        isinstance(item, dict) and item.get("symptom_name")
        for item in symptoms
    ):
        missing.append("Main symptom")

    if not isinstance(vital_signs, dict):
        missing.append("Vital signs")
        vital_signs = {}

    for field in REQUIRED_VITALS:
        value = vital_signs.get(field)

        if value is None or value == "":
            missing.append(field)
            continue

        try:
            float(value)
        except (TypeError, ValueError):
            errors.append(f"{field} must be numeric.")

    avpu = vital_signs.get("avpu")

    if avpu is None or avpu == "":
        missing.append("avpu")
    elif str(avpu).upper() not in VALID_AVPU_VALUES:
        errors.append("avpu must be A, V, P, or U.")

    return {
        "is_valid": not errors and not missing,
        "errors": errors,
        "missing_information": missing,
    }
