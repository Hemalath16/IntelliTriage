import uuid
from flask import Blueprint, request, jsonify
from services.staff_auth_service import register_staff, register_admin
from services.auth_service import verify_user
from config.supabase_client import get_admin_client

staff_bp = Blueprint("staff", __name__)

def _admin_context():
    user, error = verify_user()
    if error: return None, None, (jsonify({"error":error}),401)
    try:
        client = get_admin_client()
        role = client.table("user_roles").select("role").eq("user_id",str(user.id)).maybe_single().execute()
        if not role.data or role.data.get("role") != "admin":
            return None, None, (jsonify({"error":"Administrator access required"}),403)
        return user, client, None
    except Exception as exc:
        print("ADMIN AUTH ERROR:",repr(exc))
        return None, None, (jsonify({"error":"Unable to verify administrator access"}),500)

@staff_bp.route("/api/staff/register",methods=["POST"])
def staff_registration():
    result,error = register_staff(request.get_json(silent=True))
    if error: return jsonify({"error":error}),400
    return jsonify(result),201

@staff_bp.route("/api/staff/register-admin",methods=["POST"])
def admin_registration():
    result,error = register_admin(request.get_json(silent=True))
    if error: return jsonify({"error":error}),400
    return jsonify(result),201

@staff_bp.route("/api/staff/pending",methods=["GET"])
def pending_staff():
    user,client,failure = _admin_context()
    if failure: return failure
    try:
        result = client.table("staff_profiles").select(
            "user_id,full_name,email,phone,role,qualification,professional_registration_number,approval_status,created_at"
        ).eq("approval_status","pending").order("created_at",desc=False).execute()
        return jsonify({"pending_staff":result.data or []}),200
    except Exception as exc:
        print("PENDING STAFF ERROR:",repr(exc))
        return jsonify({"error":"Unable to retrieve pending staff"}),500

@staff_bp.route("/api/staff/<user_id>/approve",methods=["POST"])
def approve_staff(user_id):
    try: uuid.UUID(str(user_id))
    except (ValueError,TypeError,AttributeError):
        return jsonify({"error":"Invalid staff user ID"}),400
    user,client,failure = _admin_context()
    if failure: return failure
    try:
        result = client.rpc("approve_staff_profile",{
            "target_user_id":user_id,"approving_admin_id":str(user.id)
        }).execute()
        return jsonify({"message":"Staff approved successfully","staff_code":result.data}),200
    except Exception as exc:
        print("STAFF APPROVAL ERROR:",repr(exc))
        return jsonify({"error":"Staff approval failed. Check pending status and database function."}),400

@staff_bp.route("/api/staff/all",methods=["GET"])
def all_staff():
    user,client,failure = _admin_context()
    if failure: return failure
    try:
        result = client.table("staff_profiles").select(
            "user_id,staff_code,full_name,email,phone,role,qualification,professional_registration_number,approval_status,created_at,approved_at"
        ).order("created_at",desc=True).execute()
        records = result.data or []
        return jsonify({"message":"Staff records retrieved successfully","total_staff":len(records),"staff":records}),200
    except Exception as exc:
        print("ALL STAFF ERROR:",repr(exc))
        return jsonify({"error":"Unable to retrieve staff records"}),500