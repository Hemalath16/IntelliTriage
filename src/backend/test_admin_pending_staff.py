
import requests
from getpass import getpass
from config.supabase_client import supabase

BASE_URL = "http://127.0.0.1:5000"

email = input("Enter admin email: ")
password = getpass("Enter admin password: ")

try:
    # Authenticate the existing admin through Supabase Auth
    login = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    if not login.session:
        print("Admin login failed")
        raise SystemExit

    token = login.session.access_token
    print("Admin authentication successful")

    # Retrieve pending staff registrations
    response = requests.get(
        f"{BASE_URL}/api/staff/pending",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    print("API status:", response.status_code)
    print("Response:", response.json())

except Exception as error:
    print("TEST ERROR:", repr(error))
