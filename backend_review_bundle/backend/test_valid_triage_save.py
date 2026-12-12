
from getpass import getpass
from config.supabase_client import supabase
import requests

BASE_URL = "http://127.0.0.1:5000"

print("\nINTELLITRIAGE VALID TRIAGE SAVE TEST")
print("------------------------------------")

email = input("Enter nurse email: ").strip()
password = getpass("Enter nurse password: ")

try:
    auth_response = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    token = auth_response.session.access_token

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    test_data = {
        "patient_id": "2141d6f3-7b17-465f-9eca-de826e5c4846",
        "visit_id": "9516e740-7be2-45e1-9b88-013e52bbfc64",
        "urgency_level": "Routine",
        "possible_conditions": [],
        "red_flags": [],
        "explanation": {
            "summary": "Dummy test record. Not a clinical prediction."
        },
        "missing_information": []
    }

    response = requests.post(
        f"{BASE_URL}/api/triage/assessments",
        headers=headers,
        json=test_data
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 201:
        print("\nTEST PASSED: Assessment saved successfully.")
    else:
        print("\nTEST FAILED: Assessment was not saved.")

except Exception as error:
    print("TEST ERROR:", repr(error))

print("------------------------------------")
