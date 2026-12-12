
from getpass import getpass
from config.supabase_client import supabase
import requests

BASE_URL = "http://127.0.0.1:5000"

ASSESSMENT_ID = "bed0dd0e-4522-4e01-ab67-b79fad431db6"

print("\nINTELLITRIAGE DOCTOR FEEDBACK VALIDATION")
print("----------------------------------------")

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

    response = requests.post(
        f"{BASE_URL}/api/triage/assessments/{ASSESSMENT_ID}/feedback",
        headers=headers,
        json={
    "doctor_feedback": "agree"
}
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 400:
        print("\nTEST PASSED: Invalid feedback rejected.")
    elif response.status_code == 403:
        print("\nTEST PASSED: Nurse role correctly blocked.")
    else:
        print("\nTEST FAILED: Unexpected response.")

except Exception as error:
    print("TEST ERROR:", repr(error))

print("----------------------------------------")
