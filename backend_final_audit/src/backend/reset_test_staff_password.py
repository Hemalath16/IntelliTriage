from getpass import getpass
from config.supabase_client import get_admin_client

USER_ID = "23c58ed8-e508-43f9-9b75-b11b51255d0e"

print("IntelliTriage Test Account Password Reset")

password = getpass("Enter a new password: ")
confirm_password = getpass("Confirm the new password: ")

if len(password) < 8:
    print("Password must contain at least 8 characters.")

elif password != confirm_password:
    print("Passwords do not match.")

else:
    try:
        admin_client = get_admin_client()

        response = admin_client.auth.admin.update_user_by_id(
            USER_ID,
            {"password": password}
        )

        if response.user:
            print("Test account password updated successfully.")

    except Exception as error:
        print("Password reset failed:", repr(error))