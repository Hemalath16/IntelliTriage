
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

patient_id = "2141d6f3-7b17-465f-9eca-de826e5c4846"

try:
    response = requests.get(
        f"http://127.0.0.1:5000/api/triage/patients/{patient_id}/history",
        headers={"Authorization": f"Bearer {token}"},
        timeout=15
    )

    print("HTTP Status:", response.status_code)
    print("Response:", response.text)

except requests.RequestException as error:
    print("Request failed:", error)
