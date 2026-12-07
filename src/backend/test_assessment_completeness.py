
from supabase import create_client
import requests
import os
from getpass import getpass
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

EMAIL = input("Nurse email: ")
PASSWORD = getpass("Nurse password: ")

PATIENT_ID = "2141d6f3-7b17-465f-9eca-de826e5c4846"

VISIT_ID = "eadc2fdb-eb06-4ec3-b351-37a4b7fae4ec"

# Connect to Supabase
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# Nurse authentication
try:
    response = supabase.auth.sign_in_with_password({
        "email": EMAIL,
        "password": PASSWORD
    })

    access_token = response.session.access_token

    print("Nurse login successful!")

except Exception as error:
    print("Login failed:", repr(error))
    raise SystemExit

# Check assessment completeness
try:
    result = requests.post(
        "http://127.0.0.1:5000/api/clinical/assessment-completeness",
        headers={
            "Authorization": f"Bearer {access_token}"
        },
        json={
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID
        },
        timeout=15
    )

    print("HTTP Status:", result.status_code)
    print("Response:", result.text)

except requests.RequestException as error:
    print("API request failed:", error)
