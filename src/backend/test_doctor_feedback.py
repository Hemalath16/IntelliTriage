
from supabase import create_client
import requests
import os
from getpass import getpass
from dotenv import load_dotenv

load_dotenv()

supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_KEY")
)

email = input("Doctor email: ")
password = getpass("Doctor password: ")

try:
    auth = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    token = auth.session.access_token
    print("Doctor login successful!")

except Exception as error:
    print("Login failed:", repr(error))
    raise SystemExit

assessment_id = "41188ff5-52cf-4dc0-b5ba-f23fad5b58f6"

payload = {
    "doctor_feedback": "disagree",
    "corrected_urgency": "Urgent",
    "correction_reason": "Dummy software test of doctor feedback."
}

try:
    response = requests.post(
        f"http://127.0.0.1:5000/api/triage/assessments/{assessment_id}/feedback",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=15
    )

    print("HTTP Status:", response.status_code)
    print("Response:", response.text)

except requests.RequestException as error:
    print("Request failed:", error)
