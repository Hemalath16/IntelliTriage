
import requests

BASE_URL = "http://127.0.0.1:5000"

print("\nINTELLITRIAGE INVALID TOKEN TEST")
print("--------------------------------")

headers = {
    "Authorization": "Bearer invalid_test_token_12345"
}

response = requests.post(
    f"{BASE_URL}/api/triage/evaluate",
    headers=headers,
    json={
        "patient": {"age": 26, "gender": "Other"},
        "symptoms": [
            {"symptom_name": "fever", "duration": "3 days"}
        ],
        "vital_signs": {}
    }
)

print("\nHTTP Status:", response.status_code)
print("Response:", response.json())

if response.status_code == 401:
    print("\nTEST PASSED: Invalid token rejected.")
else:
    print("\nTEST FAILED: Unexpected response.")

print("--------------------------------")
