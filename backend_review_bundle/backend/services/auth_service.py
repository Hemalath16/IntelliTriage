
from flask import request
from supabase import create_client

from config.supabase_client import (
    supabase,
    SUPABASE_URL,
    SUPABASE_KEY
)


def verify_user():
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, "Authentication token is missing"

    token = auth_header.split(" ", 1)[1]

    try:
        response = supabase.auth.get_user(token)

        if not response.user:
            return None, "Invalid authentication token"

        return response.user, None

    except Exception:
        return None, "Authentication failed"


def logout_user():
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return None, "Authentication token is missing"

    access_token = auth_header.split(" ", 1)[1]

    data = request.get_json(silent=True) or {}
    refresh_token = data.get("refresh_token")

    if not refresh_token:
        return None, "Refresh token is required"

    try:
        auth_client = create_client(
            SUPABASE_URL,
            SUPABASE_KEY
        )

        auth_client.auth.set_session(
            access_token,
            refresh_token
        )

        auth_client.auth.sign_out({"scope": "local"})

        return {"message": "Logout successful"}, None

    except Exception as error:
        print("LOGOUT DEBUG:", repr(error))
        return None, "Logout failed"
