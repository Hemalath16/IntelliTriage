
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

email = input("Nurse email: ")
password = getpass("Nurse password: ")

try:
    auth = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    token = auth.session.access_token
    print("Nurse login successful!")

except Exception as error:
    print("Login failed:", repr(error))
    raise SystemExit

payload = {
    "original_symptoms": ["Fever", "Cough"],
    "original_vitals": {
        "temperature": 38.0,
        "heart_rate": 100
    },
    "modified_symptoms": ["Fever", "Cough", "Breathlessness"],
    "modified_vitals": {
        "temperature": 38.5,
        "heart_rate": 115
    }
}

try:
    response = requests.post(
        "http://127.0.0.1:5000/api/triage/what-if",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=15
    )

    print("HTTP Status:", response.status_code)
    print("Response:", response.text)

except requests.RequestException as error:
    print("Request failed:", error)

