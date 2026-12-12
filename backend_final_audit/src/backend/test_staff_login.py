
from getpass import getpass
from services.staff_login_service import login_staff

print("IntelliTriage Staff Login Test")

staff_code = input("Enter Staff ID: ")
password = getpass("Enter password: ")

try:
    result, error = login_staff({
        "staff_code": staff_code,
        "password": password
    })

    if error:
        print("Login failed:", error)
    else:
        print("Login successful")
        print("Staff details:", result["staff"])
        print("Access token received:", bool(result["access_token"]))
        print("Refresh token received:", bool(result["refresh_token"]))

except Exception as error:
    print("TEST ERROR:", repr(error))
