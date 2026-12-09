
from datetime import date
import hmac

from config.supabase_client import (
    get_admin_client,
    ADMIN_SETUP_CODE
)


def register_staff(data):
    if not isinstance(data, dict):
        return None, "Registration details are required"

    required_fields = [
        "full_name",
        "date_of_birth",
        "phone",
        "email",
        "password",
        "role"
    ]

    for field in required_fields:
        if not data.get(field):
            return None, f"{field} is required"

    role = data["role"].strip().lower()

    # Public registration cannot create Admin accounts.
    if role not in ["receptionist", "nurse", "doctor"]:
        return None, "Invalid staff role"

    if len(data["password"]) < 8:
        return None, "Password must contain at least 8 characters"

    try:
        date.fromisoformat(data["date_of_birth"])
    except (ValueError, TypeError):
        return None, "Date of birth must use YYYY-MM-DD format"

    if role in ["nurse", "doctor"]:
        if not data.get("qualification"):
            return None, "Qualification is required"

        if not data.get("professional_registration_number"):
            return None, "Professional registration number is required"

    admin_client = get_admin_client()
    user_id = None

    try:
        email = data["email"].strip().lower()

        response = admin_client.auth.admin.create_user({
            "email": email,
            "password": data["password"],
            "email_confirm": False
        })

        if not response.user:
            return None, "Account creation failed"

        user_id = response.user.id

        profile = {
            "user_id": user_id,
            "full_name": data["full_name"].strip(),
            "date_of_birth": data["date_of_birth"],
            "phone": data["phone"].strip(),
            "email": email,
            "role": role,
            "qualification": data.get("qualification"),
            "professional_registration_number": data.get(
                "professional_registration_number"
            ),
            "profile_photo_path": None,
            "approval_status": "pending"
        }

        admin_client.table("staff_profiles").insert(
            profile
        ).execute()

        return {
            "user_id": user_id,
            "approval_status": "pending",
            "message": (
                "Registration submitted for administrator approval"
            )
        }, None

    except Exception as error:
        print("STAFF REGISTRATION DEBUG:", repr(error))

        if user_id:
            try:
                admin_client.auth.admin.delete_user(user_id)
            except Exception as cleanup_error:
                print("AUTH CLEANUP ERROR:", repr(cleanup_error))

        return None, (
            "Staff registration failed. "
            "Please check the details and try again."
        )


def register_admin(data):
    if not isinstance(data, dict):
        return None, "Admin registration details are required"

    required_fields = [
        "full_name",
        "date_of_birth",
        "phone",
        "email",
        "password",
        "setup_code"
    ]

    for field in required_fields:
        if not data.get(field):
            return None, f"{field} is required"

    if not ADMIN_SETUP_CODE:
        return None, "Admin registration is not configured"

    supplied_code = str(data["setup_code"])

    if not hmac.compare_digest(
        supplied_code,
        ADMIN_SETUP_CODE
    ):
        return None, "Invalid Admin setup code"

    if len(data["password"]) < 8:
        return None, "Password must contain at least 8 characters"

    try:
        date.fromisoformat(data["date_of_birth"])
    except (ValueError, TypeError):
        return None, "Date of birth must use YYYY-MM-DD format"

    admin_client = get_admin_client()
    user_id = None

    try:
        email = data["email"].strip().lower()

        response = admin_client.auth.admin.create_user({
            "email": email,
            "password": data["password"],
            "email_confirm": False
        })

        if not response.user:
            return None, "Admin account creation failed"

        user_id = response.user.id

        result = admin_client.rpc(
            "complete_admin_setup",
            {
                "p_user_id": user_id,
                "p_full_name": data["full_name"].strip(),
                "p_date_of_birth": data["date_of_birth"],
                "p_phone": data["phone"].strip(),
                "p_email": email
            }
        ).execute()

        return {
            "user_id": user_id,
            "staff_code": result.data,
            "role": "admin",
            "approval_status": "approved",
            "message": "Admin account created successfully"
        }, None

    except Exception as error:
        print("ADMIN REGISTRATION DEBUG:", repr(error))

        if user_id:
            try:
                admin_client.auth.admin.delete_user(user_id)
            except Exception as cleanup_error:
                print("ADMIN CLEANUP ERROR:", repr(cleanup_error))

        return None, (
            "Admin registration failed. "
            "Please check the details and try again."
        )
