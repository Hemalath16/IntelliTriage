
import requests

BASE_URL = "http://127.0.0.1:5000"

email = input("Enter receptionist email: ")
password = input("Enter receptionist password: ")

login_response = requests.post(
    f"{BASE_URL}/api/auth/login",
    json={
        "staff_code": "ITU-2026-0001",
        "password": password
    }
)

if login_response.status_code != 200:
    print("Receptionist authentication failed")
    print(login_response.json())
    raise SystemExit

token = login_response.json()["access_token"]

print("Receptionist authentication successful")

# A valid UUID is used only to test authorization.
target_user_id = "2141d6f3-7b17-465f-9eca-de826e5c4846"

response = requests.post(
    f"{BASE_URL}/api/staff/{target_user_id}/approve",
    headers={
        "Authorization": f"Bearer {token}"
    }
)

print("API status:", response.status_code)
print("Response:", response.json())

if response.status_code == 403:
    print("TEST PASSED: Receptionist cannot approve staff.")
else:
    print("TEST FAILED: Unexpected authorization response.")
