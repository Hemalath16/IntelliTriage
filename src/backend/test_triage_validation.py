
from getpass import getpass
import requests

from config.supabase_client import supabase

BASE_URL = "http://127.0.0.1:5000"

print("\nINTELLITRIAGE TRIAGE API VALIDATION")
print("------------------------------------")

email = input("Enter nurse email: ").strip()
password = getpass("Enter nurse password: ")

try:
    # Authenticate directly through Supabase
    auth_response = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    if not auth_response.session:
        print("Authentication failed.")
        raise SystemExit

    access_token = auth_response.session.access_token

    print("\nNurse authentication successful!")

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    # Test 1: Empty assessment
    response = requests.post(
        f"{BASE_URL}/api/triage/evaluate",
        headers=headers,
        json={}
    )

    print("\nTest 1 - Empty Assessment")
    print("HTTP Status:", response.status_code)
    print(response.json())

    # Test 2: Invalid assessment information
    response = requests.post(
        f"{BASE_URL}/api/triage/evaluate",
        headers=headers,
        json={
            "patient": None,
            "symptoms": [],
            "vital_signs": {}
        }
    )

    print("\nTest 2 - Invalid Assessment")
    print("HTTP Status:", response.status_code)
    print(response.json())

    # Test 3: Invalid patient and visit UUIDs
    response = requests.post(
    f"{BASE_URL}/api/triage/evaluate-from-records",
    headers=headers,
    json={
        "patient_id": "invalid-id",
        "visit_id": "invalid-id",
        "assessment_id": "invalid-id"
    }
)

    print("\nTest 3 - Invalid UUID")
    print("HTTP Status:", response.status_code)
    print(response.json())

    print("\n------------------------------------")
    print("VALIDATION TESTS COMPLETED")

except Exception as error:
    print("TEST ERROR:", repr(error))
