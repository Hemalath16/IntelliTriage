
import requests
from getpass import getpass
from config.supabase_client import supabase

BASE_URL = "http://127.0.0.1:5000"

print("\nINTELLITRIAGE RECEPTIONIST ACCESS TEST")
print("--------------------------------------")

email = "kmanyatham+receptionist2@gmail.com"
password = getpass("Enter receptionist password: ")

try:
    auth_response = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    if not auth_response.session:
        print("Authentication failed.")
        raise SystemExit

    token = auth_response.session.access_token

    print("\nReceptionist authentication successful!")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    response = requests.post(
        f"{BASE_URL}/api/triage/evaluate",
        headers=headers,
        json={
            "patient": {
                "age": 26,
                "gender": "Other"
            },
            "symptoms": [
                {
                    "symptom_name": "fever",
                    "duration": "3 days"
                }
            ],
            "vital_signs": {}
        }
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 403:
        print("\nTEST PASSED: Receptionist access blocked.")
    else:
        print("\nTEST FAILED: Unexpected access response.")

except Exception as error:
    print("TEST ERROR:", repr(error))

print("--------------------------------------")
