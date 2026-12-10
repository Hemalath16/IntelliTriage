
from datetime import date
import hmac
import re

from config.supabase_client import (
    get_admin_client,
    ADMIN_SETUP_CODE
)


ALLOWED_ROLES = [
    "receptionist",
    "nurse",
    "doctor"
]


# ==================================================
# COMMON VALIDATION
# ==================================================

def _validate(data, admin=False):

    if not isinstance(data, dict):
        return "Registration details are required"

    required_fields = [
        "full_name",
        "date_of_birth",
        "phone",
        "email",
        "password"
    ]

    if admin:
        required_fields.append("setup_code")
    else:
        required_fields.append("role")

    for field in required_fields:

        value = data.get(field)

        if not isinstance(value, str) or not value.strip():
            return f"{field} is required"

    if len(data["password"]) < 8:
        return "Password must contain at least 8 characters"

    if len(data["full_name"].strip()) < 3:
        return "Full name must contain at least 3 characters"

    try:
        date.fromisoformat(data["date_of_birth"].strip())
    except (ValueError, TypeError):
        return "Date of birth must use YYYY-MM-DD format"

    try:
        date_of_birth = date.fromisoformat(
            data["date_of_birth"].strip()
        )

        if date_of_birth >= date.today():
            return "Date of birth must be in the past"

    except (ValueError, TypeError):
        return "Invalid date of birth"

    phone = data["phone"].strip()

    if len(phone) < 7 or len(phone) > 20:
        return "Phone number must contain between 7 and 20 characters"

    email = data["email"].strip()

    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return "Enter a valid email address"

    return None


# ==================================================
# REGISTER NORMAL STAFF
# ==================================================

def register_staff(data):

    error = _validate(data)

    if error:
        return None, error

    role = str(data.get("role", "")).strip().lower()

    if role not in ALLOWED_ROLES:
        return None, "Invalid staff role. Admin registration is separate."

    qualification = None
    professional_registration_number = None

    if role in ["nurse", "doctor"]:

        qualification = str(
            data.get("qualification", "")
        ).strip()

        professional_registration_number = str(
            data.get("professional_registration_number", "")
        ).strip()

        if not qualification:
            return None, "Qualification is required"

        if not professional_registration_number:
            return None, "Professional registration number is required"

    admin_client = get_admin_client()

    user_id = None

    try:

        email = data["email"].strip().lower()

        # Create Supabase Auth user.
        response = admin_client.auth.admin.create_user({
            "email": email,
            "password": data["password"],
            "email_confirm": True
        })

        if not response.user:
            return None, "Staff account creation failed"

        user_id = str(response.user.id)

        # Create staff profile.
        # Normal staff remain pending until Admin approval.
        profile = {
            "user_id": user_id,
            "full_name": data["full_name"].strip(),
            "date_of_birth": data["date_of_birth"].strip(),
            "phone": data["phone"].strip(),
            "email": email,
            "role": role,
            "qualification": qualification,
            "professional_registration_number": (
                professional_registration_number
            ),
            "profile_photo_path": None,
            "approval_status": "pending"
        }

        admin_client.table("staff_profiles").insert(
            profile
        ).execute()

        return {
            "user_id": user_id,
            "role": role,
            "approval_status": "pending",
            "message": (
                "Registration submitted successfully. "
                "Please wait for administrator approval."
            )
        }, None

    except Exception as error:

        print("STAFF REGISTRATION ERROR:", repr(error))

        # Delete Auth user if profile creation failed.
        if user_id:

            try:
                admin_client.auth.admin.delete_user(user_id)

            except Exception as cleanup_error:
                print(
                    "STAFF AUTH CLEANUP ERROR:",
                    repr(cleanup_error)
                )

        return None, (
            "Staff registration failed. "
            "Please check the details and try again."
        )


# ==================================================
# REGISTER THE FIRST ADMIN
# ==================================================

def register_admin(data):

    error = _validate(data, admin=True)

    if error:
        return None, error

    if not ADMIN_SETUP_CODE:
        return None, "Admin registration is not configured on the server"

    supplied_code = data["setup_code"].strip()

    configured_code = str(ADMIN_SETUP_CODE).strip()

    if not hmac.compare_digest(
        supplied_code,
        configured_code
    ):
        return None, "Invalid Admin setup code"

    admin_client = get_admin_client()

    user_id = None

    try:

        email = data["email"].strip().lower()

        # Create the Admin Auth account.
        response = admin_client.auth.admin.create_user({
            "email": email,
            "password": data["password"],
            "email_confirm": True
        })

        if not response.user:
            return None, "Admin account creation failed"

        user_id = str(response.user.id)

        # This database function must:
        # 1. Check whether Admin setup is already completed.
        # 2. Ensure that no other Admin exists.
        # 3. Insert the Admin staff profile.
        # 4. Insert the Admin role.
        # 5. Mark the one-time setup as completed.
        #
        # These database operations must be atomic.
        result = admin_client.rpc(
            "complete_admin_setup",
            {
                "p_user_id": user_id,
                "p_full_name": data["full_name"].strip(),
                "p_date_of_birth": data["date_of_birth"].strip(),
                "p_phone": data["phone"].strip(),
                "p_email": email
            }
        ).execute()

        staff_code = result.data

        if not staff_code:
            raise ValueError(
                "Admin setup did not return a staff code"
            )

        return {
            "user_id": user_id,
            "staff_code": staff_code,
            "role": "admin",
            "approval_status": "approved",
            "message": "Admin account created successfully"
        }, None

    except Exception as error:

        print("ADMIN REGISTRATION ERROR:", repr(error))

        # Clean up Auth user if database setup failed.
        if user_id:

            try:
                admin_client.auth.admin.delete_user(user_id)

            except Exception as cleanup_error:
                print(
                    "ADMIN AUTH CLEANUP ERROR:",
                    repr(cleanup_error)
                )

        return None, (
            "Admin registration failed. "
            "Check whether setup was already completed "
            "and inspect the backend logs."
        )
