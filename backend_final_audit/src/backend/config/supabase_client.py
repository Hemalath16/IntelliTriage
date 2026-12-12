import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
ADMIN_SETUP_CODE = os.getenv("ADMIN_SETUP_CODE")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Supabase credentials are missing. Check backend .env.")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def get_authenticated_client(access_token):
    client = create_client(SUPABASE_URL, SUPABASE_KEY)
    client.postgrest.auth(access_token)
    return client

admin_supabase = (
    create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    if SUPABASE_SERVICE_ROLE_KEY else None
)

def get_admin_client():
    if admin_supabase is None:
        raise ValueError("SUPABASE_SERVICE_ROLE_KEY is not configured.")
    return admin_supabase