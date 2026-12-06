
from supabase import create_client

from config.supabase_client import (
    SUPABASE_URL,
    SUPABASE_KEY,
    get_admin_client
)


def login_staff(data):
    staff_code = data.get("staff_code", "").strip().upper()
    password = data.get("password", "")

    if not staff_code or not password:
        return None, "Staff ID and password are required"

    if not isinstance(password, str):
        return None, "Invalid login details"

    try:
        admin_client = get_admin_client()

        # Find the approved staff profile
        profile_response = (
            admin_client.table("staff_profiles")
            .select(
                "user_id, staff_code, full_name, email, "
                "role, approval_status"
            )
            .eq("staff_code", staff_code)
            .maybe_single()
            .execute()
        )

        profile = profile_response.data

        if not profile:
            return None, "Invalid Staff ID or password"

        if profile["approval_status"] != "approved":
            return None, "Your account is awaiting administrator approval"

        # Create a fresh authentication client for this login
        auth_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY
        )

        # Authenticate with the registered email and password
        auth_response = auth_client.auth.sign_in_with_password({
            "email": profile["email"],
            "password": password
        })

        if not auth_response.user or not auth_response.session:
            return None, "Invalid Staff ID or password"

        # Confirm authenticated account matches staff profile
        if auth_response.user.id != profile["user_id"]:
            return None, "Account verification failed"

        return {
            "message": "Login successful",
            "staff": {
                "user_id": profile["user_id"],
                "staff_code": profile["staff_code"],
                "full_name": profile["full_name"],
                "role": profile["role"]
            },
            "access_token": auth_response.session.access_token,
            "refresh_token": auth_response.session.refresh_token
        }, None

    except Exception as error:
        print("STAFF LOGIN DEBUG:", repr(error))
        return None, "Login failed. Please check your credentials and try again."
