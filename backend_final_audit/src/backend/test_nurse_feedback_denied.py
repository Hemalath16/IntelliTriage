
from getpass import getpass
import requests

from config.supabase_client import supabase

BASE_URL = "http://127.0.0.1:5000"

ASSESSMENT_ID = "41188ff5-52cf-4dc0-b5ba-f23fad5b58f6"


def main():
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
            "Authorization": f"Bearer {token}"
        }

        # Test 1: Nurse cannot submit doctor feedback
        feedback_response = requests.post(
            f"{BASE_URL}/api/triage/assessments/"
            f"{ASSESSMENT_ID}/feedback",
            headers=headers,
            json={"doctor_feedback": "agree"},
            timeout=15
        )

        print("\nTEST 1: Doctor feedback submission")
        print("HTTP Status:", feedback_response.status_code)
        print("Response:", feedback_response.text)

        # Test 2: Nurse cannot access feedback history
        history_response = requests.get(
            f"{BASE_URL}/api/triage/assessments/"
            f"{ASSESSMENT_ID}/feedback-history",
            headers=headers,
            timeout=15
        )

        print("\nTEST 2: Doctor feedback history")
        print("HTTP Status:", history_response.status_code)
        print("Response:", history_response.text)

        if (
            feedback_response.status_code == 403
            and history_response.status_code == 403
        ):
            print("\nALL TESTS PASSED")
            print("Nurses cannot submit doctor feedback.")
            print("Nurses cannot retrieve doctor feedback history.")
        else:
            print("\nTEST FAILED")
            print("Expected HTTP 403 from both endpoints.")

    except Exception as error:
        print("\nTEST ERROR:", repr(error))


if __name__ == "__main__":
    main()
