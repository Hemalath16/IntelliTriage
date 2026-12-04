
def validate_what_if_input(
    original_symptoms,
    original_vitals,
    modified_symptoms,
    modified_vitals
):
    errors = []

    if not isinstance(original_symptoms, list):
        errors.append("Original symptoms must be a list.")

    if not isinstance(modified_symptoms, list):
        errors.append("Modified symptoms must be a list.")

    if not isinstance(original_vitals, dict):
        errors.append("Original vital signs must be an object.")

    if not isinstance(modified_vitals, dict):
        errors.append("Modified vital signs must be an object.")

    return {
        "is_valid": len(errors) == 0,
        "validation_errors": errors
    }


def normalize_symptoms(symptoms):
    return {
        item.strip().lower()
        for item in symptoms
        if isinstance(item, str) and item.strip()
    }


def compare_vital_signs(original_vitals, modified_vitals):
    changes = []

    all_fields = set(original_vitals) | set(modified_vitals)

    for field in sorted(all_fields):
        original_value = original_vitals.get(field)
        modified_value = modified_vitals.get(field)

        if original_value != modified_value:
            changes.append({
                "vital_sign": field,
                "original_value": original_value,
                "modified_value": modified_value
            })

    return changes


def simulate_assessment(
    original_symptoms,
    original_vitals,
    modified_symptoms,
    modified_vitals
):
    validation = validate_what_if_input(
        original_symptoms,
        original_vitals,
        modified_symptoms,
        modified_vitals
    )

    if not validation["is_valid"]:
        return {
            "simulation_status": "invalid_input",
            "is_valid": False,
            "validation_errors": validation["validation_errors"],
            "urgency_prediction": None
        }

    original_set = normalize_symptoms(original_symptoms)
    modified_set = normalize_symptoms(modified_symptoms)

    added_symptoms = sorted(modified_set - original_set)
    removed_symptoms = sorted(original_set - modified_set)

    vital_changes = compare_vital_signs(
        original_vitals,
        modified_vitals
    )

    total_changes = (
        len(added_symptoms)
        + len(removed_symptoms)
        + len(vital_changes)
    )

    return {
        "is_valid": True,
        "original_scenario": {
            "symptoms": original_symptoms,
            "vital_signs": original_vitals
        },
        "modified_scenario": {
            "symptoms": modified_symptoms,
            "vital_signs": modified_vitals
        },
        "comparison": {
            "added_symptoms": added_symptoms,
            "removed_symptoms": removed_symptoms,
            "changed_vital_signs": vital_changes,
            "total_changes": total_changes
        },
        "simulation_status": "comparison_completed",
        "urgency_prediction": None,
        "note": (
            "Input differences were identified successfully. "
            "Clinical urgency prediction requires approved "
            "clinical rules and has not been performed."
        )
    }
