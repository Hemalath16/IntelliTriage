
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
    "patient": {
        "age": 35,
        "gender": "Female"
    },
    "symptoms": [
        {
            "symptom_name": "Fever",
            "duration": "3 days"
        },
        {
            "symptom_name": "Cough",
            "duration": "2 days"
        }
    ],
    "vital_signs": {
        "temperature": 38.2,
        "heart_rate": 90,
        "respiratory_rate": 20,
        "systolic_bp": 120,
        "diastolic_bp": 80,
        "oxygen_saturation": 98
    }
}

try:
    response = requests.post(
        "http://127.0.0.1:5000/api/triage/evaluate",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json=payload,
        timeout=15
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.text)

    if response.status_code == 200:
        print("\nTriage evaluation endpoint working!")

except requests.RequestException as error:
    print("Request failed:", error)

