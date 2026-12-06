from services.triage_engine_service import (
    validate_engine_input,
    validate_engine_output,
    run_triage_engine
)

patient = {"age": 26, "gender": "Other"}

symptoms = [
    {"symptom_name": "fever", "duration": "3 days"}
]

vital_signs = {
    "temperature": 36.8,
    "heart_rate": 78,
    "respiratory_rate": 18,
    "systolic_bp": 120,
    "diastolic_bp": 80,
    "oxygen_saturation": 98,
    "avpu": "A",
}

print("\nINTELLITRIAGE ENGINE TEST")
print("--------------------------------")

print("\nTest 1 - Input Validation:")
input_result = validate_engine_input(patient, symptoms, vital_signs)
print(input_result)
assert input_result["is_valid"]

print("\nTest 2 - Incomplete Output Rejection:")
incomplete_output = {
    "evaluation_status": "awaiting_clinical_rules",
    "urgency_level": None,
    "possible_conditions": [],
    "red_flags": [],
    "missing_information": [],
    "explanation": {
        "summary": "Classification pending.",
        "clinical_rule_explanation": "No approved engine connected."
    }
}
result = validate_engine_output(incomplete_output)
print(result)
assert not result["is_valid"]

print("\nTest 3 - Valid Output Structure:")
sample_output = {
    "evaluation_status": "completed",
    "urgency_level": "Routine",
    "red_flags": [],
    "possible_conditions": [],
    "missing_information": [],
    "explanation": {
        "summary": "Illustrative structure test only.",
        "clinical_rule_explanation": "Illustrative explanation only."
    }
}
result = validate_engine_output(sample_output)
print(result)
assert result["is_valid"]

print("\nTest 4 - Engine Execution:")
engine_result = run_triage_engine(patient, symptoms, vital_signs)
print(engine_result)
assert engine_result["evaluation_status"] == "awaiting_clinical_rules"
assert engine_result["urgency_level"] is None

print("\nALL ENGINE INTERFACE TESTS PASSED")
print("--------------------------------")

