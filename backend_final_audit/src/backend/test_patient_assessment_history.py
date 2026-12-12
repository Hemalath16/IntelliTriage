
from getpass import getpass
from config.supabase_client import supabase
import requests

BASE_URL = "http://127.0.0.1:5000"

PATIENT_ID = "2141d6f3-7b17-465f-9eca-de826e5c4846"

print("\nINTELLITRIAGE PATIENT HISTORY TEST")
print("----------------------------------")

email = input("Enter nurse email: ").strip()
password = getpass("Enter nurse password: ")

try:
    auth_response = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    token = auth_response.session.access_token

    headers = {
        "Authorization": f"Bearer {token}"
    }

    response = requests.get(
        f"{BASE_URL}/api/triage/patients/{PATIENT_ID}/history",
        headers=headers
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 200:
        assessments = response.json().get("assessment_history", [])

        print("\nNumber of assessments:", len(assessments))

        if any(
            item.get("id") == "bed0dd0e-4522-4e01-ab67-b79fad431db6"
            for item in assessments
        ):
            print("TEST PASSED: Newly saved assessment found in history.")
        else:
            print("TEST FAILED: New assessment not found in history.")

    else:
        print("TEST FAILED: History retrieval unsuccessful.")

except Exception as error:
    print("TEST ERROR:", repr(error))

print("----------------------------------")
