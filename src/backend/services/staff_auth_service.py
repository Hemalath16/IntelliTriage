from datetime import date
import hmac
from config.supabase_client import get_admin_client, ADMIN_SETUP_CODE

def _validate(data, admin=False):
    if not isinstance(data, dict):
        return "Registration details are required"
    required = ["full_name","date_of_birth","phone","email","password"]
    if admin:
        required.append("setup_code")
    for key in required:
        if not isinstance(data.get(key), str) or not data[key].strip():
            return f"{key} is required"
    if len(data["password"]) < 8:
        return "Password must contain at least 8 characters"
    try:
        date.fromisoformat(data["date_of_birth"])
    except ValueError:
        return "Date of birth must use YYYY-MM-DD format"
    if len(data["full_name"].strip()) < 3:
        return "Full name must contain at least 3 characters"
    return None

ALLOWED_ROLES = ["receptionist", "nurse", "doctor"]


def register_staff(data):
<<<<<<< HEAD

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

    role = str(data["role"]).strip().lower()

    if role not in ALLOWED_ROLES:
        return None, "Invalid staff role"

    if len(data["password"]) < 8:
        return None, "Password must contain at least 8 characters"

    try:
        date.fromisoformat(data["date_of_birth"])
    except (ValueError, TypeError):
        return None, "Date of birth must use YYYY-MM-DD format"

    if role in ["nurse", "doctor"]:
        if not str(data.get("qualification", "")).strip():
            return None, "Qualification is required"

        if not str(data.get("professional_registration_number", "")).strip():
            return None, "Professional registration number is required"

    specialization = None

    if role == "doctor":
        specialization = str(
            data.get("specialization", "")
        ).strip()

        if not specialization:
            return None, "Doctor specialization is required"

    admin_client = get_admin_client()
=======
    error = _validate(data)
    if error: return None, error
    role = str(data.get("role","")).strip().lower()
    if role not in ("receptionist","nurse","doctor"):
        return None, "Invalid staff role. Admin registration is separate."
    if role in ("nurse","doctor"):
        if not str(data.get("qualification","")).strip():
            return None, "Qualification is required"
        if not str(data.get("professional_registration_number","")).strip():
            return None, "Professional registration number is required"
    client = get_admin_client()
>>>>>>> backend
    user_id = None
    try:
        email = data["email"].strip().lower()
<<<<<<< HEAD

        response = admin_client.auth.admin.create_user({
            "email": email,
            "password": data["password"],
            "email_confirm": True
        })

        if not response.user:
            return None, "Account creation failed"

        user_id = str(response.user.id)

        profile = {
            "user_id": user_id,
            "full_name": data["full_name"].strip(),
            "date_of_birth": data["date_of_birth"],
            "phone": data["phone"].strip(),
            "email": email,
            "role": role,
            "qualification": data.get("qualification") or None,
            "professional_registration_number": (
                data.get("professional_registration_number") or None
            ),
            "specialization": specialization,
            "profile_photo_path": None,
            "approval_status": "pending"
        }

        admin_client.table("staff_profiles").insert(
            profile
        ).execute()

        return {
            "user_id": user_id,
            "approval_status": "pending",
            "message": "Registration submitted for administrator approval"
        }, None

    except Exception as error:
        print("STAFF REGISTRATION ERROR:", repr(error))

        if user_id:
            try:
                admin_client.auth.admin.delete_user(user_id)
            except Exception as cleanup_error:
                print("AUTH CLEANUP ERROR:", repr(cleanup_error))

        return None, "Staff registration failed. Please check the details."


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

    if not hmac.compare_digest(
        str(data["setup_code"]),
        str(ADMIN_SETUP_CODE)
    ):
=======
        created = client.auth.admin.create_user({
            "email": email, "password": data["password"], "email_confirm": False
        })
        if not created.user: return None, "Staff account creation failed"
        user_id = str(created.user.id)
        client.table("staff_profiles").insert({
            "user_id": user_id, "full_name": data["full_name"].strip(),
            "date_of_birth": data["date_of_birth"], "phone": data["phone"].strip(),
            "email": email, "role": role,
            "qualification": data.get("qualification") or None,
            "professional_registration_number": data.get("professional_registration_number") or None,
            "profile_photo_path": None, "approval_status": "pending"
        }).execute()
        return {"user_id":user_id,"approval_status":"pending",
                "message":"Registration submitted for administrator approval"}, None
    except Exception as exc:
        print("STAFF REGISTRATION ERROR:",repr(exc))
        if user_id:
            try: client.auth.admin.delete_user(user_id)
            except Exception as cleanup: print("AUTH CLEANUP ERROR:",repr(cleanup))
        return None, "Staff registration failed. Check the details and try again."

def register_admin(data):
    error = _validate(data, admin=True)
    if error: return None, error
    if not ADMIN_SETUP_CODE:
        return None, "Admin registration is not configured on the server"
    if not hmac.compare_digest(str(data["setup_code"]), str(ADMIN_SETUP_CODE)):
>>>>>>> backend
        return None, "Invalid Admin setup code"
    client = get_admin_client()
    user_id = None
    try:
        email = data["email"].strip().lower()
<<<<<<< HEAD

        response = admin_client.auth.admin.create_user({
            "email": email,
            "password": data["password"],
            "email_confirm": True
        })

        if not response.user:
            return None, "Admin account creation failed"

        user_id = str(response.user.id)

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
        print("ADMIN REGISTRATION ERROR:", repr(error))

        if user_id:
            try:
                admin_client.auth.admin.delete_user(user_id)
            except Exception as cleanup_error:
                print("ADMIN CLEANUP ERROR:", repr(cleanup_error))

        return None, "Admin registration failed. Please check the details."
=======
        created = client.auth.admin.create_user({
            "email":email,"password":data["password"],"email_confirm":False
        })
        if not created.user: return None, "Admin account creation failed"
        user_id = str(created.user.id)
        result = client.rpc("complete_admin_setup",{
            "p_user_id":user_id,"p_full_name":data["full_name"].strip(),
            "p_date_of_birth":data["date_of_birth"],"p_phone":data["phone"].strip(),
            "p_email":email
        }).execute()
        return {"user_id":user_id,"staff_code":result.data,"role":"admin",
                "approval_status":"approved","message":"Admin account created successfully"}, None
    except Exception as exc:
        print("ADMIN REGISTRATION ERROR:",repr(exc))
        if user_id:
            try: client.auth.admin.delete_user(user_id)
            except Exception as cleanup: print("ADMIN AUTH CLEANUP ERROR:",repr(cleanup))
        return None, "Admin registration failed. Check whether setup was already completed and inspect backend logs."
>>>>>>> backend
