
def validate_what_if_input(
    original_symptoms,
    original_vitals,
    modified_symptoms,
    modified_vitals,
    original_observations=None,
    modified_observations=None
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

    for label, symptoms in [
        ("Original", original_symptoms),
        ("Modified", modified_symptoms)
    ]:
        if isinstance(symptoms, list):
            for item in symptoms:
                if isinstance(item, str):
                    if not item.strip():
                        errors.append(
                            f"{label} symptoms contain an empty symptom."
                        )
                elif isinstance(item, dict):
                    name = item.get("symptom_name")
                    if not isinstance(name, str) or not name.strip():
                        errors.append(
                            f"{label} symptom objects require symptom_name."
                        )
                else:
                    errors.append(
                        f"{label} symptoms must contain strings or symptom objects."
                    )

    for label, observations in [
        ("Original", original_observations),
        ("Modified", modified_observations)
    ]:
        if observations is None:
            continue

        if not isinstance(observations, list):
            errors.append(
                f"{label} clinical observations must be a list."
            )
            continue

        seen_names = set()

        for observation in observations:
            if not isinstance(observation, dict):
                errors.append(
                    f"{label} clinical observations must contain objects."
                )
                continue

            name = observation.get("observation_name")

            if not isinstance(name, str) or not name.strip():
                errors.append(
                    f"{label} observations require observation_name."
                )
                continue

            normalized_name = name.strip().casefold()

            if normalized_name in seen_names:
                errors.append(
                    f"{label} observations contain duplicate names: {normalized_name}."
                )

            seen_names.add(normalized_name)

            status = observation.get("status")

            if not isinstance(status, str) or status.upper() not in [
                "YES", "NO", "NOT_ASSESSED", "UNKNOWN"
            ]:
                errors.append(
                    f"{label} observation {name} has an invalid status."
                )

    return {
        "is_valid": len(errors) == 0,
        "validation_errors": errors
    }


def get_symptom_name(item):
    if isinstance(item, str):
        return item.strip()

    if isinstance(item, dict):
        name = item.get("symptom_name")
        if isinstance(name, str):
            return name.strip()

    return ""


def normalize_symptoms(symptoms):
    normalized = {}

    for item in symptoms:
        name = get_symptom_name(item)

        if name:
            normalized[name.casefold()] = name

    return normalized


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


def normalize_observations(observations):
    normalized = {}

    if observations is None:
        return normalized

    for observation in observations:
        name = observation["observation_name"].strip().casefold()
        normalized[name] = observation

    return normalized


def compare_clinical_observations(
    original_observations,
    modified_observations
):
    original = normalize_observations(original_observations)
    modified = normalize_observations(modified_observations)

    added = []
    removed = []
    changed = []

    for name in sorted(modified.keys() - original.keys()):
        added.append(modified[name])

    for name in sorted(original.keys() - modified.keys()):
        removed.append(original[name])

    for name in sorted(original.keys() & modified.keys()):
        if original[name] != modified[name]:
            changed.append({
                "observation_name": name,
                "original": original[name],
                "modified": modified[name]
            })

    return {
        "added_observations": added,
        "removed_observations": removed,
        "changed_observations": changed
    }


def simulate_assessment(
    original_symptoms,
    original_vitals,
    modified_symptoms,
    modified_vitals,
    original_observations=None,
    modified_observations=None
):
    validation = validate_what_if_input(
        original_symptoms,
        original_vitals,
        modified_symptoms,
        modified_vitals,
        original_observations,
        modified_observations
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

    added_symptoms = sorted(
        modified_set[key]
        for key in modified_set.keys() - original_set.keys()
    )

    removed_symptoms = sorted(
        original_set[key]
        for key in original_set.keys() - modified_set.keys()
    )

    vital_changes = compare_vital_signs(
        original_vitals,
        modified_vitals
    )

    observation_comparison = compare_clinical_observations(
        original_observations,
        modified_observations
    )

    total_changes = (
        len(added_symptoms)
        + len(removed_symptoms)
        + len(vital_changes)
        + len(observation_comparison["added_observations"])
        + len(observation_comparison["removed_observations"])
        + len(observation_comparison["changed_observations"])
    )

    return {
        "is_valid": True,
        "original_scenario": {
            "symptoms": original_symptoms,
            "vital_signs": original_vitals,
            "clinical_observations": original_observations
        },
        "modified_scenario": {
            "symptoms": modified_symptoms,
            "vital_signs": modified_vitals,
            "clinical_observations": modified_observations
        },
        "comparison": {
            "added_symptoms": added_symptoms,
            "removed_symptoms": removed_symptoms,
            "changed_vital_signs": vital_changes,
            **observation_comparison,
            "total_changes": total_changes
        },
        "simulation_status": "comparison_completed",
        "urgency_prediction": None,
        "requires_clinician_review": True,
        "note": (
            "Scenario differences were identified. "
            "This comparison does not determine clinical urgency "
            "or replace professional clinical assessment."
        )
    }
