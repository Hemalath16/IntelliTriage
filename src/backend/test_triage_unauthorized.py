
import requests

BASE_URL = "http://127.0.0.1:5000"

print("\nINTELLITRIAGE UNAUTHORIZED ACCESS TEST")
print("--------------------------------------")

response = requests.post(
    f"{BASE_URL}/api/triage/evaluate",
    json={
        "patient": {"age": 26, "gender": "Other"},
        "symptoms": [
            {"symptom_name": "fever", "duration": "3 days"}
        ],
        "vital_signs": {}
    }
)

print("HTTP Status:", response.status_code)
print("Response:", response.json())

if response.status_code == 401:
    print("\nTEST PASSED: Unauthorized access blocked.")
else:
    print("\nTEST FAILED: Unexpected response.")

print("--------------------------------------")
