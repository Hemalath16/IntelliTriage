
import requests
from getpass import getpass

BASE_URL = "http://127.0.0.1:5000"

staff_code = input("Enter Staff ID: ")
password = getpass("Enter password: ")

try:
    # Login
    login = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={
            "staff_code": staff_code,
            "password": password
        }
    )

    if login.status_code != 200:
        print("Login failed:", login.json())
        raise SystemExit

    session = login.json()

    access_token = session["access_token"]
    refresh_token = session["refresh_token"]

    print("Login: SUCCESS")

    # Logout
    logout = requests.post(
        f"{BASE_URL}/api/auth/logout",
        headers={
            "Authorization": f"Bearer {access_token}"
        },
        json={
            "refresh_token": refresh_token
        }
    )

    print("Logout status:", logout.status_code)
    print("Logout response:", logout.json())

except requests.exceptions.ConnectionError:
    print("Backend server is not running.")

except Exception as error:
    print("TEST ERROR:", repr(error))
