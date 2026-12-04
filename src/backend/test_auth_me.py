import requests
from getpass import getpass

BASE_URL = "http://127.0.0.1:5000"

print("IntelliTriage Authentication Test")

staff_code = input("Enter Staff ID: ")
password = getpass("Enter password: ")

try:
    # Step 1: Login
    login_response = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={
            "staff_code": staff_code,
            "password": password
        }
    )

    print("\nLogin Status:", login_response.status_code)

    if login_response.status_code != 200:
        print(login_response.json())
        raise SystemExit

    token = login_response.json()["access_token"]

    # Step 2: Retrieve authenticated staff details
    profile_response = requests.get(
        f"{BASE_URL}/api/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    print("Profile Status:", profile_response.status_code)
    print("Response:", profile_response.json())

except requests.exceptions.ConnectionError:
    print("Backend server is not running.")

except Exception as error:
    print("TEST ERROR:", repr(error))