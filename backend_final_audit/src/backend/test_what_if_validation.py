
from services.what_if_service import simulate_assessment

print("\nINTELLITRIAGE WHAT-IF VALIDATION TEST")
print("-------------------------------------")

result = simulate_assessment(
    original_symptoms="Fever",
    original_vitals={},
    modified_symptoms=["Fever", "Cough"],
    modified_vitals={}
)

print("\nTest 1 - Invalid Original Symptoms")
print(result)

if (
    result["simulation_status"] == "invalid_input"
    and result["is_valid"] is False
):
    print("\nTEST PASSED: Invalid input rejected.")
else:
    print("\nTEST FAILED.")

print("-------------------------------------")
