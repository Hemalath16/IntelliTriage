
from getpass import getpass
from config.supabase_client import supabase
import requests

BASE_URL = "http://127.0.0.1:5000"

print("\nINTELLITRIAGE WHAT-IF API VALIDATION")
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
        "Authorization": f"Bearer {token}"
    }

    response = requests.post(
        f"{BASE_URL}/api/triage/what-if",
        headers=headers,
        json={
            "original_symptoms": "Fever",
            "original_vitals": {},
            "modified_symptoms": ["Fever", "Cough"],
            "modified_vitals": {}
        }
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 400:
        print("\nTEST PASSED: Invalid input rejected by Flask API.")
    else:
        print("\nTEST FAILED: Unexpected response.")

except Exception as error:
    print("TEST ERROR:", repr(error))

print("------------------------------------")

