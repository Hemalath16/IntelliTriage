from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path.cwd()
TARGET = ROOT / "src" / "backend" / "routes" / "nurse.py"
BACKUP = TARGET.with_name("nurse.py.pre_visits_avpu_integration_20261209.bak")
MARKER = "# INTELLITRIAGE_VISITS_GET_AND_AVPU_INTEGRATION"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one match for {label}; found {count}. "
            "No project files were changed."
        )
    return source.replace(old, new, 1)


def main() -> None:
    if not (ROOT / ".git").exists():
        raise RuntimeError(
            "Run this installer from the IntelliTriage repository root "
            "(the folder containing .git)."
        )
    if not TARGET.is_file():
        raise FileNotFoundError(f"Missing target file: {TARGET}")

    source = TARGET.read_text(encoding="utf-8")
    if MARKER in source:
        print("GET visits and AVPU integration already applied; no changes made.")
        return

    if re.search(r"(?m)^(<<<<<<<|=======|>>>>>>>)", source):
        raise RuntimeError(
            "nurse.py still contains Git conflict markers. No project files were changed."
        )

    if '"/api/nurse/visits", methods=["GET"]' in source or "def get_visits(" in source:
        raise RuntimeError(
            "A GET visits route already exists. Review it manually; no project files were changed."
        )

    visits_route = '''

# --------------------------------------------------
# GET: Retrieve visits
# Optional query parameter: patient_id
# --------------------------------------------------

@nurse_bp.route("/api/nurse/visits", methods=["GET"])
def get_visits():

    user, client, error_response = get_user_client(
        ["nurse", "doctor", "receptionist"]
    )

    if error_response:
        return error_response

    patient_id = request.args.get("patient_id")

    if patient_id:
        try:
            patient_id = str(uuid.UUID(patient_id))
        except (ValueError, TypeError, AttributeError):
            return jsonify({"error": "Invalid patient ID"}), 400

    try:
        query = (
            client.table("visits")
            .select("*")
            .order("created_at", desc=True)
        )

        if patient_id:
            query = query.eq("patient_id", patient_id)

        result = query.execute()

        return jsonify({
            "message": "Visits retrieved successfully",
            "visits": result.data
        }), 200

    except Exception as error:
        print("GET VISITS ERROR:", repr(error))
        return jsonify({
            "error": "Unable to retrieve visits"
        }), 500


# INTELLITRIAGE_VISITS_GET_AND_AVPU_INTEGRATION
'''

    visit_anchor = '''\n\n# --------------------------------------------------
# POST: Record vital signs
# --------------------------------------------------
'''
    source = replace_once(
        source,
        visit_anchor,
        visits_route + visit_anchor,
        "position before POST vital-sign route",
    )

    old_fields = '''    fields = [
        "temperature",
        "heart_rate",
        "respiratory_rate",
        "systolic_bp",
        "diastolic_bp",
        "oxygen_saturation"
    ]
'''
    new_fields = '''    fields = [
        "temperature",
        "heart_rate",
        "respiratory_rate",
        "systolic_bp",
        "diastolic_bp",
        "oxygen_saturation",
        "avpu"
    ]
'''
    source = replace_once(source, old_fields, new_fields, "vital-sign field list")

    old_value_block = '''        if value is None:
            values[field] = None
            continue

        if isinstance(value, bool) or not isinstance(value, (int, float)):
'''
    new_value_block = '''        if value is None:
            values[field] = None
            continue

        if field == "avpu":
            if (
                not isinstance(value, str)
                or value.strip().upper() not in ["A", "V", "P", "U"]
            ):
                return jsonify({
                    "error": "avpu must be A, V, P, or U"
                }), 400

            values[field] = value.strip().upper()
            continue

        if isinstance(value, bool) or not isinstance(value, (int, float)):
'''
    source = replace_once(
        source,
        old_value_block,
        new_value_block,
        "vital-sign value validation block",
    )

    # Validate expected resulting structure before any writes.
    if re.search(r"(?m)^(<<<<<<<|=======|>>>>>>>)", source):
        raise RuntimeError("Conflict markers detected after patch; no files were changed.")
    if source.count("def get_visits(") != 1:
        raise RuntimeError("GET visits route validation failed; no files were changed.")
    if '"/api/nurse/visits", methods=["GET"]' not in source:
        raise RuntimeError("GET visits route decorator validation failed; no files were changed.")
    if '        "avpu"\n' not in source:
        raise RuntimeError("AVPU field validation failed; no files were changed.")
    if 'value.strip().upper() not in ["A", "V", "P", "U"]' not in source:
        raise RuntimeError("AVPU value validation failed; no files were changed.")

    if BACKUP.exists():
        raise FileExistsError(f"Backup already exists; refusing to overwrite: {BACKUP}")

    shutil.copy2(TARGET, BACKUP)
    TARGET.write_text(source.rstrip() + "\n", encoding="utf-8", newline="\n")

    print("GET visits and AVPU integration applied successfully.")
    print("Modified:")
    print("  - src/backend/routes/nurse.py")
    print("Backup:")
    print("  - src/backend/routes/nurse.py.pre_visits_avpu_integration_20261209.bak")
    print("Reminder: confirm public.vital_signs.avpu exists in Supabase before sending AVPU values.")


if __name__ == "__main__":
    main()
