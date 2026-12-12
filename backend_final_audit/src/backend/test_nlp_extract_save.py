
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
    "patient_id": "2141d6f3-7b17-465f-9eca-de826e5c4846",
    "visit_id": "9516e740-7be2-45e1-9b88-013e52bbfc64",
    "symptom_text": (
        "Patient reports Fever, Cough and Headache for three days."
    )
}

try:
    response = requests.post(
        "http://127.0.0.1:5000/api/nlp/extract-and-save",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=20
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.text)

except requests.RequestException as error:
    print("Request failed:", error)
