"""
IntelliTriage staff authentication service.

Authenticates approved staff using their Staff Code
and Supabase Auth password.
"""

"""
IntelliTriage staff authentication service.

Authenticates approved staff using their Staff Code
and Supabase Auth password.
"""

from supabase import create_client

from config.supabase_client import (
    SUPABASE_URL,
    SUPABASE_KEY,
    get_admin_client,
)


def login_staff(data):
    """Authenticate an approved staff member."""

    if not isinstance(data, dict):
        return None, "Login details are required"

    staff_code = data.get("staff_code")
    password = data.get("password")

    if not isinstance(staff_code, str):
        return None, "Valid Staff ID is required"

    if not isinstance(password, str):
        return None, "Valid password is required"

    staff_code = staff_code.strip().upper()

    if not staff_code or not password:
        return None, "Staff ID and password are required"

    try:
        # Find the staff account using the server-only admin client.
        admin_client = get_admin_client()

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

        # Only administrator-approved staff can log in.
        if profile.get("approval_status") != "approved":
            return None, (
                "Your account is awaiting administrator approval"
            )

        email = profile.get("email")
        user_id = profile.get("user_id")

        if not email or not user_id:
            return None, "Staff account configuration is incomplete"

        # Authenticate the staff member using Supabase Auth.
        auth_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY
        )

        auth_response = auth_client.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        if not auth_response.user or not auth_response.session:
            return None, "Invalid Staff ID or password"

        # Verify that the authenticated account matches the profile.
        if str(auth_response.user.id) != str(user_id):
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

        return None, (
            "Login failed. Please check your credentials and try again."
<<<<<<< HEAD
        )
=======
        )
>>>>>>> backend
