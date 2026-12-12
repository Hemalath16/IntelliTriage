
from getpass import getpass
from config.supabase_client import supabase
import requests

BASE_URL = "http://127.0.0.1:5000"

ASSESSMENT_ID = "bed0dd0e-4522-4e01-ab67-b79fad431db6"

print("\nINTELLITRIAGE ASSESSMENT RETRIEVAL TEST")
print("---------------------------------------")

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
        f"{BASE_URL}/api/triage/assessments/{ASSESSMENT_ID}",
        headers=headers
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 200:
        print("\nTEST PASSED: Assessment retrieved successfully.")
    else:
        print("\nTEST FAILED: Assessment retrieval failed.")

except Exception as error:
    print("TEST ERROR:", repr(error))

print("---------------------------------------")
