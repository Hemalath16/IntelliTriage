
from getpass import getpass
from config.supabase_client import supabase

email = input("Enter receptionist email: ").strip()
password = getpass("Enter receptionist password: ")

try:
    response = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    if response.session:
        print("DIRECT SUPABASE LOGIN: SUCCESS")
        print("User ID:", response.user.id)
    else:
        print("DIRECT SUPABASE LOGIN: FAILED")

except Exception as error:
    print("DIRECT LOGIN ERROR:", repr(error))
