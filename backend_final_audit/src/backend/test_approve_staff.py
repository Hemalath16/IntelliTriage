
import requests
from getpass import getpass
from config.supabase_client import supabase

BASE_URL = "http://127.0.0.1:5000"

ADMIN_EMAIL = input("Enter admin email: ")
ADMIN_PASSWORD = getpass("Enter admin password: ")

STAFF_USER_ID = "23c58ed8-e508-43f9-9b75-b11b51255d0e"

try:
    # Authenticate administrator
    login = supabase.auth.sign_in_with_password({
        "email": ADMIN_EMAIL,
        "password": ADMIN_PASSWORD
    })

    if not login.session:
        print("Admin login failed")
        raise SystemExit

    token = login.session.access_token
    print("Admin authentication successful")

    # Approve the pending receptionist
    response = requests.post(
        f"{BASE_URL}/api/staff/{STAFF_USER_ID}/approve",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    print("Approval API status:", response.status_code)
    print("Approval response:", response.json())

except Exception as error:
    print("TEST ERROR:", repr(error))
