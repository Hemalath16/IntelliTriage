
import getpass
import requests

from supabase import create_client
from config.supabase_client import SUPABASE_URL, SUPABASE_KEY

BASE_URL = "http://127.0.0.1:5000"

ADMIN_EMAIL = "kmanyatham@gmail.com"

print("ADMIN AUTHENTICATION")

password = getpass.getpass("Enter Admin Password: ")

# Authenticate directly with Supabase
auth_client = create_client(SUPABASE_URL, SUPABASE_KEY)

try:
    auth_response = auth_client.auth.sign_in_with_password({
        "email": ADMIN_EMAIL,
        "password": password
    })

    if not auth_response.session:
        print("Admin login failed.")
        raise SystemExit

    access_token = auth_response.session.access_token

    print("\nAdmin login: SUCCESS")

except Exception as error:
    print("\nAdmin login failed:", error)
    raise SystemExit

# Request all staff records
try:
    response = requests.get(
        f"{BASE_URL}/api/staff/all",
        headers={
            "Authorization": f"Bearer {access_token}"
        },
        timeout=15
    )

    print("\nAll Staff Endpoint Status:", response.status_code)
    print("Response:", response.json())

    if response.status_code == 200:
        print("\nSUCCESS: Administrator retrieved all staff records.")

    elif response.status_code == 403:
        print("\nFAILED: Admin role was not recognized.")

    else:
        print("\nCheck the error response.")

except requests.RequestException as error:
    print("\nBackend request failed:", error)
