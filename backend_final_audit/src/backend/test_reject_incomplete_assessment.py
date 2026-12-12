
from getpass import getpass
import requests

from config.supabase_client import supabase

BASE_URL = "http://127.0.0.1:5000"

PATIENT_ID = "2141d6f3-7b17-465f-9eca-de826e5c4846"
VISIT_ID = "eadc2fdb-eb06-4ec3-b351-37a4b7fae4ec"


def get_assessment_count():
    result = (
        supabase.table("triage_assessments")
        .select("id")
        .eq("patient_id", PATIENT_ID)
        .execute()
    )
    return len(result.data or [])


print("\nINTELLITRIAGE INCOMPLETE ASSESSMENT REJECTION TEST")
print("--------------------------------------------------")

email = input("Nurse email: ").strip()
password = getpass("Nurse password: ")

try:
    auth = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    token = auth.session.access_token

    print("\nNurse login successful!")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    before_count = get_assessment_count()
    print("Assessment count before request:", before_count)

    response = requests.post(
        f"{BASE_URL}/api/triage/assessments",
        headers=headers,
        json={
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID
        },
        timeout=20
    )

    print("\nHTTP Status:", response.status_code)
    print("Response:", response.text)

    after_count = get_assessment_count()
    print("\nAssessment count after request:", after_count)

    if response.status_code == 409 and before_count == after_count:
        print("\nTEST PASSED")
        print("Incomplete assessment was rejected.")
        print("No new assessment record was inserted.")

    else:
        print("\nTEST NOT PASSED")
        print("Check the response and database counts.")

except Exception as error:
    print("\nTEST ERROR:", repr(error))

print("--------------------------------------------------")
