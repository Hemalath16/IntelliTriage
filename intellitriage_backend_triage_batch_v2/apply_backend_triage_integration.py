from __future__ import annotations

import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
BACKEND = ROOT / "src" / "backend"
MARKER = "# INTELLITRIAGE_OBSERVATION_API_INTEGRATION"


def require_file(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Required project file not found: {path}")
    return path.read_text(encoding="utf-8")


def replace_once(text: str, old: str, new: str, description: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one match for {description}; found {count}. "
            "No project files were changed."
        )
    return text.replace(old, new, 1)


def append_nurse_routes(source: str) -> str:
    if MARKER in source:
        return source

    old_imports = "import math\nimport uuid\n\nfrom flask import Blueprint, request, jsonify"
    new_imports = (
        "import math\nimport uuid\nfrom datetime import datetime, timezone\n\n"
        "from flask import Blueprint, request, jsonify"
    )
    source = replace_once(source, old_imports, new_imports, "nurse.py imports")

    block = r'''

# INTELLITRIAGE_OBSERVATION_API_INTEGRATION
# Observation records are append-only. Repeated observation codes are allowed.
# The assessment_id identifies one assessment session within a visit.


def _integration_uuid(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _integration_recorded_at(value):
    """Return a timezone-aware ISO timestamp, defaulting to UTC now."""
    if value is None or value == "":
        return datetime.now(timezone.utc).isoformat()

    if not isinstance(value, str):
        raise ValueError("recorded_at must be an ISO 8601 date-time string")

    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        raise ValueError("recorded_at must be a valid ISO 8601 date-time")

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("recorded_at must include a timezone offset")

    return parsed.isoformat()


def _integration_visit(client, visit_id):
    result = (
        client.table("visits")
        .select("id, patient_id")
        .eq("id", visit_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/observations",
    methods=["POST"],
)
def save_clinical_observations(visit_id):
    user, client, error_response = get_user_client(["nurse", "doctor"])
    if error_response:
        return error_response

    visit_id = _integration_uuid(visit_id)
    if not visit_id:
        return jsonify({"error": "Invalid visit ID"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON data is required"}), 400

    assessment_id = _integration_uuid(data.get("assessment_id"))
    if not assessment_id:
        return jsonify({
            "error": "A valid assessment_id is required for observation history"
        }), 400

    observations = data.get("observations")
    if not isinstance(observations, list) or not observations:
        return jsonify({
            "error": "A non-empty observations list is required"
        }), 400
    if len(observations) > 200:
        return jsonify({"error": "Too many observations in one request"}), 400

    allowed_statuses = {"YES", "NO", "NOT_ASSESSED", "UNKNOWN"}
    allowed_value_types = {"BOOLEAN", "NUMERIC", "TEXT"}

    try:
        visit = _integration_visit(client, visit_id)
        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        rows = []
        for index, item in enumerate(observations):
            if not isinstance(item, dict):
                return jsonify({
                    "error": f"Observation at position {index} must be an object"
                }), 400

            code = item.get("observation_code")
            value_type = item.get("value_type")
            status = item.get("status")

            if not isinstance(code, str) or not code.strip():
                return jsonify({
                    "error": f"Observation at position {index} requires observation_code"
                }), 400

            value_type = value_type.upper() if isinstance(value_type, str) else value_type
            status = status.upper() if isinstance(status, str) else status
            if value_type not in allowed_value_types:
                return jsonify({"error": "value_type must be BOOLEAN, NUMERIC, or TEXT"}), 400
            if status not in allowed_statuses:
                return jsonify({"error": "Invalid observation status"}), 400

            supplied_values = [
                item.get("boolean_value"),
                item.get("numeric_value"),
                item.get("text_value"),
                item.get("value"),
            ]
            boolean_value = numeric_value = text_value = None
            unit = item.get("unit")
            if unit is not None and not isinstance(unit, str):
                return jsonify({"error": "unit must be text"}), 400
            if unit is not None:
                unit = unit.strip() or None

            if status in {"NOT_ASSESSED", "UNKNOWN"}:
                if any(value is not None for value in supplied_values):
                    return jsonify({
                        "error": "NOT_ASSESSED and UNKNOWN observations must not contain a value"
                    }), 400
                unit = None
            elif value_type == "BOOLEAN":
                supplied = item.get("boolean_value", item.get("value"))
                if not isinstance(supplied, bool):
                    return jsonify({"error": "BOOLEAN observations require a boolean value"}), 400
                if (status == "YES" and supplied is not True) or (status == "NO" and supplied is not False):
                    return jsonify({"error": "BOOLEAN value must agree with YES or NO status"}), 400
                boolean_value = supplied
            elif value_type == "NUMERIC":
                supplied = item.get("numeric_value", item.get("value"))
                if status == "YES":
                    if isinstance(supplied, bool) or not isinstance(supplied, (int, float)) or not math.isfinite(supplied):
                        return jsonify({"error": "NUMERIC YES requires a finite numeric value"}), 400
                    numeric_value = supplied
                elif supplied is not None:
                    return jsonify({"error": "NUMERIC NO must not contain a numeric value"}), 400
            else:  # TEXT
                supplied = item.get("text_value", item.get("value"))
                if status == "YES":
                    if not isinstance(supplied, str) or not supplied.strip():
                        return jsonify({"error": "TEXT YES requires a non-empty text value"}), 400
                    text_value = supplied.strip()
                elif supplied is not None:
                    return jsonify({"error": "TEXT NO must not contain a text value"}), 400

            name = item.get("observation_name")
            if name is not None and not isinstance(name, str):
                return jsonify({"error": "observation_name must be text"}), 400
            name = name.strip() if isinstance(name, str) and name.strip() else code.strip()

            notes = item.get("notes")
            if notes is not None and not isinstance(notes, str):
                return jsonify({"error": "notes must be text"}), 400

            try:
                recorded_at = _integration_recorded_at(item.get("recorded_at"))
            except ValueError as error:
                return jsonify({"error": str(error)}), 400

            # Deliberately no uniqueness check on (visit_id, observation_code).
            rows.append({
                "patient_id": visit["patient_id"],
                "visit_id": visit_id,
                "assessment_id": assessment_id,
                "observation_code": code.strip().lower(),
                "observation_name": name,
                "value_type": value_type,
                "status": status,
                "boolean_value": boolean_value,
                "numeric_value": numeric_value,
                "text_value": text_value,
                "unit": unit,
                "notes": notes.strip() if isinstance(notes, str) and notes.strip() else None,
                "recorded_at": recorded_at,
                "recorded_by": user.id,
            })

        result = client.table("clinical_observations").insert(rows).execute()
        return jsonify({
            "message": "Clinical observations saved successfully",
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "observations": result.data or rows,
        }), 201

    except Exception as error:
        print("SAVE CLINICAL OBSERVATIONS ERROR:", repr(error))
        return jsonify({"error": "Failed to save clinical observations"}), 500


@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/observations",
    methods=["GET"],
)
def get_clinical_observations(visit_id):
    user, client, error_response = get_user_client(["nurse", "doctor"])
    if error_response:
        return error_response

    visit_id = _integration_uuid(visit_id)
    if not visit_id:
        return jsonify({"error": "Invalid visit ID"}), 400

    assessment_id = request.args.get("assessment_id")
    if assessment_id:
        assessment_id = _integration_uuid(assessment_id)
        if not assessment_id:
            return jsonify({"error": "Invalid assessment_id"}), 400

    try:
        visit = _integration_visit(client, visit_id)
        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        query = (
            client.table("clinical_observations")
            .select("*")
            .eq("visit_id", visit_id)
            .order("recorded_at", desc=True)
        )
        if assessment_id:
            query = query.eq("assessment_id", assessment_id)
        result = query.execute()

        return jsonify({
            "message": "Clinical observations retrieved successfully",
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "observations": result.data or [],
        }), 200

    except Exception as error:
        print("GET CLINICAL OBSERVATIONS ERROR:", repr(error))
        return jsonify({"error": "Failed to retrieve clinical observations"}), 500


@nurse_bp.route(
    "/api/nurse/visits/<visit_id>/pregnancy",
    methods=["PATCH"],
)
def update_pregnancy_assessment(visit_id):
    user, client, error_response = get_user_client(["nurse", "doctor"])
    if error_response:
        return error_response

    visit_id = _integration_uuid(visit_id)
    if not visit_id:
        return jsonify({"error": "Invalid visit ID"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON data is required"}), 400

    pregnancy_status = data.get("pregnancy_status")
    evidence_source = data.get("evidence_source")
    allowed_statuses = {"PREGNANT", "NOT_PREGNANT", "UNKNOWN", "NOT_ASSESSED"}
    allowed_sources = {"REPORTED", "TEST_CONFIRMED", "CLINICIAN_CONFIRMED", "UNKNOWN"}

    if pregnancy_status not in allowed_statuses:
        return jsonify({"error": "Invalid pregnancy_status"}), 400
    if evidence_source not in allowed_sources:
        return jsonify({"error": "Invalid evidence_source"}), 400
    if pregnancy_status in {"UNKNOWN", "NOT_ASSESSED"} and evidence_source != "UNKNOWN":
        return jsonify({"error": "UNKNOWN or NOT_ASSESSED requires UNKNOWN evidence_source"}), 400
    if pregnancy_status in {"PREGNANT", "NOT_PREGNANT"} and evidence_source == "UNKNOWN":
        return jsonify({"error": "A known pregnancy status requires an evidence source"}), 400

    try:
        visit = _integration_visit(client, visit_id)
        if not visit:
            return jsonify({"error": "Visit not found"}), 404

        update_data = {
            "pregnancy_status": pregnancy_status,
            "pregnancy_evidence_source": evidence_source,
            "pregnancy_assessed_at": datetime.now(timezone.utc).isoformat(),
            "pregnancy_assessed_by": user.id,
        }
        result = (
            client.table("visits")
            .update(update_data)
            .eq("id", visit_id)
            .execute()
        )
        return jsonify({
            "message": "Pregnancy assessment updated successfully",
            "visit": result.data or [],
        }), 200

    except Exception as error:
        print("UPDATE PREGNANCY ASSESSMENT ERROR:", repr(error))
        return jsonify({"error": "Failed to update pregnancy assessment"}), 500
'''
    return source.rstrip() + "\n" + block + "\n"


def build_observation_contract_module() -> str:
    return '''"""Adapter between Supabase clinical_observations and Adult IITT history.

Repeated rows are preserved in history and reduced to one latest,
unambiguous observation per code for the requested assessment.
"""

from services.adult_iitt_observation_history_service import (
    build_current_observation_snapshot,
)


ALLOWED_VALUE_TYPES = {"BOOLEAN", "NUMERIC", "TEXT"}


def build_current_observation_snapshot_from_database_rows(
    database_rows,
    visit_id,
    assessment_id,
):
    if not isinstance(database_rows, list):
        return {
            "is_valid": False,
            "errors": ["Database observation rows must be a list."],
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "history": [],
            "current_observations": [],
            "conflicting_observations": [],
        }

    normalized_rows = []
    errors = []

    for index, row in enumerate(database_rows):
        if not isinstance(row, dict):
            errors.append(f"Database observation row {index} must be an object.")
            continue

        value_type = row.get("value_type")
        if not isinstance(value_type, str) or value_type.upper() not in ALLOWED_VALUE_TYPES:
            errors.append(f"Database observation row {index} has an invalid value_type.")
            continue
        value_type = value_type.upper()

        code = row.get("observation_code")
        if not isinstance(code, str) or not code.strip():
            errors.append(f"Database observation row {index} requires observation_code.")
            continue

        if value_type == "BOOLEAN":
            value = row.get("boolean_value")
        elif value_type == "NUMERIC":
            value = row.get("numeric_value")
        else:
            value = row.get("text_value")

        normalized_rows.append({
            "visit_id": row.get("visit_id"),
            "assessment_id": row.get("assessment_id"),
            "observation_code": code.strip().lower(),
            # Use the canonical observation_code as the rules-engine key.
            # Keep any human-readable database label separately for display.
            "observation_name": code.strip().lower(),
            "observation_label": row.get("observation_name"),
            "value_type": value_type,
            "status": row.get("status"),
            "value": value,
            "unit": row.get("unit"),
            "notes": row.get("notes"),
            "recorded_at": row.get("recorded_at"),
            "recorded_by": row.get("recorded_by"),
        })

    if errors:
        return {
            "is_valid": False,
            "errors": errors,
            "visit_id": visit_id,
            "assessment_id": assessment_id,
            "history": [],
            "current_observations": [],
            "conflicting_observations": [],
        }

    snapshot = build_current_observation_snapshot(
        normalized_rows,
        visit_id,
        assessment_id,
    )

    # Keep both the canonical code and a human-readable observation name.
    for observation in snapshot.get("current_observations", []):
        observation.setdefault(
            "observation_name",
            observation.get("observation_code"),
        )

    return snapshot
'''


def replace_triage_loader(source: str) -> str:
    import_block = (
        "from services.triage_engine_service import (\n"
        "    run_triage_engine,\n"
        "    validate_engine_output\n"
        ")"
    )
    import_replacement = import_block + "\n\nfrom services.clinical_observation_contract_service import (\n    build_current_observation_snapshot_from_database_rows,\n)"
    source = replace_once(source, import_block, import_replacement, "triage.py service imports")

    start = source.find("def load_visit_assessment_records(")
    end_marker = "# 1. Evaluate manually supplied assessment inputs"
    end = source.find(end_marker, start)
    if start < 0 or end < 0:
        raise RuntimeError("Could not locate the saved-visit loader section in triage.py; no project files were changed.")

    replacement = '''def load_visit_assessment_records(client, patient_id, visit_id, assessment_id):
    """Load one visit and one assessment's observations without mixing reassessments."""
    patient_result = (
        client.table("patients")
        .select("id, date_of_birth, gender")
        .eq("id", patient_id)
        .single()
        .execute()
    )
    if not patient_result.data:
        raise ValueError("Patient not found")

    patient = dict(patient_result.data)
    patient["age"] = calculate_age(patient.get("date_of_birth"))

    visit_result = (
        client.table("visits")
        .select(
            "id, patient_id, pregnancy_status, pregnancy_evidence_source, "
            "pregnancy_assessed_at, pregnancy_assessed_by"
        )
        .eq("id", visit_id)
        .single()
        .execute()
    )
    if not visit_result.data:
        raise ValueError("Visit not found")

    visit = visit_result.data
    if visit.get("patient_id") != patient_id:
        raise ValueError("Visit does not belong to this patient")

    # Member 2's visit-level context is normalized to Member 3's accepted values.
    patient["pregnancy_status"] = (
        visit.get("pregnancy_status") or "NOT_ASSESSED"
    )
    patient["pregnancy_evidence_source"] = (
        visit.get("pregnancy_evidence_source") or "UNKNOWN"
    )
    patient["pregnancy_assessed_at"] = visit.get("pregnancy_assessed_at")
    patient["pregnancy_assessed_by"] = visit.get("pregnancy_assessed_by")

    symptoms_result = (
        client.table("patient_symptoms")
        .select("symptom_name, description, duration, severity")
        .eq("visit_id", visit_id)
        .execute()
    )
    symptoms = deduplicate_symptoms(symptoms_result.data or [])

    vitals_result = (
        client.table("vital_signs")
        .select("*")
        .eq("visit_id", visit_id)
        .order("recorded_at", desc=True)
        .limit(1)
        .execute()
    )
    vital_records = vitals_result.data or []
    vital_signs = vital_records[0] if vital_records else {}

    observations_result = (
        client.table("clinical_observations")
        .select(
            "observation_id, visit_id, assessment_id, observation_code, "
            "observation_name, value_type, status, boolean_value, "
            "numeric_value, text_value, unit, notes, recorded_at, recorded_by"
        )
        .eq("visit_id", visit_id)
        .eq("assessment_id", assessment_id)
        .order("recorded_at", desc=True)
        .execute()
    )

    snapshot = build_current_observation_snapshot_from_database_rows(
        observations_result.data or [],
        visit_id,
        assessment_id,
    )
    if not snapshot["is_valid"]:
        raise ValueError(
            "Stored clinical observation history is invalid: "
            + "; ".join(snapshot.get("errors", []))
        )

    clinical_observations = list(snapshot["current_observations"])

    # Conflicting latest findings are explicitly represented as UNKNOWN,
    # never converted into YES or NO and never silently used as a finding.
    for conflict in snapshot.get("conflicting_observations", []):
        conflict_records = conflict.get("records", [])
        latest_record = conflict_records[0] if conflict_records else {}
        code = conflict.get("observation_code")
        if not code:
            continue
        clinical_observations.append({
            "observation_code": code,
            "observation_name": code,
            "value_type": latest_record.get("value_type", "TEXT"),
            "status": "UNKNOWN",
            "value": None,
            "unit": None,
            "notes": conflict.get("reason", "Conflicting latest observations require clinician review."),
            "recorded_at": latest_record.get("recorded_at"),
        })

    return patient, symptoms, vital_signs, clinical_observations, visit, snapshot


def evaluate_saved_visit(client, patient_id, visit_id, assessment_id):
    (
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
        visit,
        snapshot,
    ) = load_visit_assessment_records(
        client,
        patient_id,
        visit_id,
        assessment_id,
    )

    # Member 3's evaluator remains in draft/shadow mode. It cannot set urgency.
    result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        clinical_observations,
    )
    result["clinical_observation_history"] = {
        "visit_id": visit_id,
        "assessment_id": assessment_id,
        "history_record_count": snapshot.get("history_record_count", 0),
        "current_observation_count": snapshot.get("current_observation_count", 0),
        "conflicting_observations": snapshot.get("conflicting_observations", []),
    }
    return result


'''
    source = source[:start] + replacement + source[end:]

    # Both saved-record endpoints must identify the assessment session.
    old_extract = '    patient_id = data.get("patient_id")\n    visit_id = data.get("visit_id")'
    new_extract = old_extract + '\n    assessment_id = data.get("assessment_id")'
    if source.count(old_extract) != 2:
        raise RuntimeError("Expected two saved-record request payload blocks in triage.py; no project files were changed.")
    source = source.replace(old_extract, new_extract)

    # main currently has two equivalent validation blocks with slightly
    # different invalid-ID wording ("patient ID" vs "patient"). Match both
    # forms without depending on that cosmetic wording.
    old_required_pattern = re.compile(
        r'    if not patient_id or not visit_id:\s*'
        r'return jsonify\(\{\s*"error":\s*"Patient ID and visit ID are required"\s*\}\), 400\s*'
        r'if not valid_uuid\(patient_id\) or not valid_uuid\(visit_id\):\s*'
        r'return jsonify\(\{"error":\s*"Invalid patient(?: ID)? or visit ID"\}\), 400'
    )
    new_required = '''    if not patient_id or not visit_id or not assessment_id:
        return jsonify({
            "error": "Patient ID, visit ID and assessment ID are required"
        }), 400

    if (
        not valid_uuid(patient_id)
        or not valid_uuid(visit_id)
        or not valid_uuid(assessment_id)
    ):
        return jsonify({"error": "Invalid patient, visit or assessment ID"}), 400'''
    matches = list(old_required_pattern.finditer(source))
    if len(matches) != 2:
        raise RuntimeError(
            "Expected two saved-record UUID validation blocks in triage.py "
            "(supporting both current main-branch error-message variants); "
            f"found {len(matches)}. No project files were changed."
        )
    source = old_required_pattern.sub(lambda _match: new_required, source)

    old_eval_call = "        result = evaluate_saved_visit(client, patient_id, visit_id)"
    new_eval_call = "        result = evaluate_saved_visit(client, patient_id, visit_id, assessment_id)"
    source = replace_once(source, old_eval_call, new_eval_call, "evaluate-from-records call")

    old_save_call = '''        engine_result = evaluate_saved_visit(
            client,
            patient_id,
            visit_id
        )'''
    new_save_call = '''        engine_result = evaluate_saved_visit(
            client,
            patient_id,
            visit_id,
            assessment_id,
        )'''
    source = replace_once(source, old_save_call, new_save_call, "save-assessment evaluation call")

    old_assessment_data = '''        assessment_data = {
            "patient_id": patient_id,
            "visit_id": visit_id,'''
    new_assessment_data = '''        assessment_data = {
            # Reuse the assessment-session UUID that scopes its observations.
            "id": assessment_id,
            "patient_id": patient_id,
            "visit_id": visit_id,'''
    source = replace_once(source, old_assessment_data, new_assessment_data, "triage assessment insert data")
    return source


def patch_pregnancy_input(source: str) -> str:
    old = '''VALID_PREGNANCY_STATUSES = [
    "PREGNANT",
    "NOT_PREGNANT",
    "UNKNOWN",
    "NOT_APPLICABLE",
]'''
    new = '''VALID_PREGNANCY_STATUSES = [
    "PREGNANT",
    "NOT_PREGNANT",
    "UNKNOWN",
    "NOT_ASSESSED",
    "NOT_APPLICABLE",
]'''
    source = replace_once(source, old, new, "pregnancy status list")
    source = source.replace(
        '"UNKNOWN, or NOT_APPLICABLE."',
        '"UNKNOWN, NOT_ASSESSED, or NOT_APPLICABLE."',
    )
    return source


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> None:
    if not (ROOT / ".git").exists():
        raise SystemExit("Run this script from the IntelliTriage repository root (the folder containing .git).")

    nurse_path = BACKEND / "routes" / "nurse.py"
    triage_path = BACKEND / "routes" / "triage.py"
    input_path = BACKEND / "services" / "adult_iitt_input_service.py"

    nurse_source = require_file(nurse_path)
    triage_source = require_file(triage_path)
    input_source = require_file(input_path)

    # All existing files are prepared and validated before any write occurs.
    patched_nurse = append_nurse_routes(nurse_source)
    patched_triage = replace_triage_loader(triage_source)
    patched_input = patch_pregnancy_input(input_source)

    new_files = {
        BACKEND / "services" / "clinical_observation_contract_service.py": build_observation_contract_module(),
        BACKEND / "test_clinical_observation_contract_integration.py": TESTS,
        BACKEND / "migrations" / "20261209_add_assessment_scoped_observations.sql": MIGRATION,
        BACKEND / "docs" / "INITIAL_INTEGRATION_OBSERVATION_CONTRACT.md": DOCUMENTATION,
    }

    # Refuse to overwrite untracked files with potentially user-owned content.
    for path in new_files:
        if path.exists():
            raise SystemExit(f"Refusing to overwrite existing file: {path}")

    modifications = {
        nurse_path: patched_nurse,
        triage_path: patched_triage,
        input_path: patched_input,
    }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for path, content in modifications.items():
        backup = path.with_suffix(path.suffix + f".pre_observation_integration_{timestamp}.bak")
        shutil.copy2(path, backup)
        write_text(path, content)

    for path, content in new_files.items():
        write_text(path, content)

    print("Backend + triage observation integration patch applied.")
    print("Modified existing files:")
    for path in modifications:
        print(f"  - {path.relative_to(ROOT)}")
    print("Created files:")
    for path in new_files:
        print(f"  - {path.relative_to(ROOT)}")
    print("Backup copies were created beside each modified file.")
    print("IMPORTANT: Apply the SQL migration in Supabase before exercising the new endpoints.")
    print("IMPORTANT: The frontend must generate one UUID per assessment session and reuse it for saves and evaluation.")


TESTS = '''import unittest

from services.adult_iitt_input_service import validate_adult_iitt_input
from services.clinical_observation_contract_service import (
    build_current_observation_snapshot_from_database_rows,
)


VISIT_ID = "visit-1"
ASSESSMENT_ID = "assessment-1"


def db_row(code, status, recorded_at, value_type="BOOLEAN", value=None, assessment_id=ASSESSMENT_ID):
    row = {
        "visit_id": VISIT_ID,
        "assessment_id": assessment_id,
        "observation_code": code,
        "observation_name": code,
        "value_type": value_type,
        "status": status,
        "unit": None,
        "notes": None,
        "recorded_at": recorded_at,
        "recorded_by": "nurse-1",
        "boolean_value": None,
        "numeric_value": None,
        "text_value": None,
    }
    if value_type == "BOOLEAN":
        row["boolean_value"] = value
    elif value_type == "NUMERIC":
        row["numeric_value"] = value
    elif value_type == "TEXT":
        row["text_value"] = value
    return row


class TestStoredObservationAdapter(unittest.TestCase):
    def test_repeated_code_keeps_history_and_uses_latest_for_this_assessment(self):
        rows = [
            db_row("stridor", "NO", "2026-12-09T10:00:00+05:30", value=False),
            db_row("stridor", "YES", "2026-12-09T10:10:00+05:30", value=True),
            db_row("stridor", "NO", "2026-12-09T10:20:00+05:30", value=False, assessment_id="assessment-2"),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertTrue(result["is_valid"], result["errors"])
        self.assertEqual(result["history_record_count"], 2)
        self.assertEqual(result["current_observation_count"], 1)
        self.assertEqual(result["current_observations"][0]["status"], "YES")
        self.assertTrue(result["current_observations"][0]["value"])

    def test_conflicting_equal_latest_timestamp_is_not_selected(self):
        timestamp = "2026-12-09T10:10:00+05:30"
        rows = [
            db_row("stridor", "YES", timestamp, value=True),
            db_row("stridor", "NO", timestamp, value=False),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertTrue(result["is_valid"], result["errors"])
        self.assertEqual(result["current_observations"], [])
        self.assertEqual(len(result["conflicting_observations"]), 1)

    def test_timezone_naive_timestamp_is_rejected(self):
        rows = [
            db_row("stridor", "YES", "2026-12-09T10:10:00", value=True),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertFalse(result["is_valid"])

    def test_unknown_value_type_is_rejected(self):
        rows = [
            db_row("stridor", "YES", "2026-12-09T10:10:00+05:30", value_type="OBJECT"),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertFalse(result["is_valid"])

    def test_empty_observation_history_is_valid_and_empty(self):
        result = build_current_observation_snapshot_from_database_rows(
            [], VISIT_ID, ASSESSMENT_ID
        )
        self.assertTrue(result["is_valid"], result["errors"])
        self.assertEqual(result["current_observations"], [])


class TestPregnancyStatusContract(unittest.TestCase):
    def test_member2_not_assessed_status_is_accepted_by_member3_input_validator(self):
        result = validate_adult_iitt_input(
            {
                "age": 30,
                "pregnancy_status": "NOT_ASSESSED",
                "pregnancy_evidence_source": "UNKNOWN",
            },
            [{"symptom_name": "test complaint"}],
            {
                "heart_rate": 80,
                "respiratory_rate": 18,
                "temperature": 37.0,
                "oxygen_saturation": 98,
                "avpu": "A",
            },
            [],
        )
        self.assertTrue(result["is_valid"], result["errors"])


if __name__ == "__main__":
    unittest.main()
'''

MIGRATION = '''-- IntelliTriage initial integration: observation history contract.
-- Review the target schema before running. This migration intentionally does
-- not add a UNIQUE constraint on (visit_id, observation_code).

DO $$
BEGIN
    IF to_regclass('public.clinical_observations') IS NULL THEN
        RAISE EXCEPTION 'public.clinical_observations must exist before this migration';
    END IF;
    IF to_regclass('public.visits') IS NULL THEN
        RAISE EXCEPTION 'public.visits must exist before this migration';
    END IF;
END
$$;

-- Nullable for backwards compatibility with older visit-level observation rows.
-- New API requests require a valid assessment_id.
ALTER TABLE public.clinical_observations
    ADD COLUMN IF NOT EXISTS assessment_id uuid;

CREATE INDEX IF NOT EXISTS idx_clinical_observations_visit_assessment_code_time
    ON public.clinical_observations
    (visit_id, assessment_id, observation_code, recorded_at DESC);

ALTER TABLE public.visits
    ADD COLUMN IF NOT EXISTS pregnancy_status text NOT NULL DEFAULT 'NOT_ASSESSED',
    ADD COLUMN IF NOT EXISTS pregnancy_evidence_source text NOT NULL DEFAULT 'UNKNOWN',
    ADD COLUMN IF NOT EXISTS pregnancy_assessed_at timestamptz,
    ADD COLUMN IF NOT EXISTS pregnancy_assessed_by uuid;

COMMENT ON COLUMN public.clinical_observations.assessment_id IS
    'UUID identifying the assessment session; repeated observation_code values are allowed.';
COMMENT ON COLUMN public.visits.pregnancy_status IS
    'Visit-level pregnancy assessment status; NOT_ASSESSED is distinct from NOT_PREGNANT.';
'''

DOCUMENTATION = '''# Initial integration: backend and Adult IITT observation contract

## What this batch connects

- The nurse observation API stores `visit_id`, `assessment_id`, `observation_code`, typed value, status, timezone-aware `recorded_at`, and server-derived `recorded_by`.
- Repeated observation codes are retained as history. No uniqueness rule is introduced for `(visit_id, observation_code)`.
- Saved-visit triage reads only the rows matching both `visit_id` and `assessment_id`.
- The Member 3 history adapter selects the latest unambiguous row per code for that assessment. Conflicting rows at the same latest timestamp are exposed as `UNKNOWN` and returned in `clinical_observation_history` for review.
- Pregnancy fields saved at visit level are passed to Member 3's input validator. `NOT_ASSESSED` is accepted as a distinct state.
- The existing Member 3 `triage_engine_service.py` on `main` is preserved. Candidate results remain shadow/review-only; this patch does not enable final urgency classification.

## Required database migration

Apply `src/backend/migrations/20261209_add_assessment_scoped_observations.sql` in Supabase SQL Editor before using the new endpoints. The migration adds the `assessment_id` column and the visit-level pregnancy fields. It deliberately does not create a foreign key from observations to `triage_assessments`, because observation rows are recorded during an assessment session before a final triage result may be saved. When a validated assessment is eventually saved, its `triage_assessments.id` reuses the assessment session UUID.

Older observation rows remain with `assessment_id IS NULL`. They are not mixed into a newly scoped assessment.

## API contract

### Save observations

`POST /api/nurse/visits/{visit_id}/observations`

```json
{
  "assessment_id": "UUID generated once when an assessment session begins",
  "observations": [
    {
      "observation_code": "stridor",
      "observation_name": "Stridor",
      "value_type": "BOOLEAN",
      "status": "NO",
      "boolean_value": false,
      "numeric_value": null,
      "text_value": null,
      "unit": null,
      "notes": null
    }
  ]
}
```

The API fills `recorded_at` with UTC time when omitted and always derives `recorded_by` from the authenticated user. A supplied timestamp must include a timezone offset. `observation_code` must be the canonical machine code from the Adult IITT observation catalogue (for example `respiratory_distress`); the triage evaluator uses this code, not the human-readable label. Every reassessment in the same visit must use a new assessment UUID; every repeated save belonging to the same assessment must reuse that UUID.

### Retrieve observations

`GET /api/nurse/visits/{visit_id}/observations?assessment_id={assessment_id}`

Omitting `assessment_id` returns visit history across assessment sessions. Triage evaluation always filters by both visit and assessment.

### Update pregnancy status

`PATCH /api/nurse/visits/{visit_id}/pregnancy`

```json
{
  "pregnancy_status": "NOT_ASSESSED",
  "evidence_source": "UNKNOWN"
}
```

Allowed statuses: `PREGNANT`, `NOT_PREGNANT`, `UNKNOWN`, `NOT_ASSESSED`.
Allowed evidence sources: `REPORTED`, `TEST_CONFIRMED`, `CLINICIAN_CONFIRMED`, `UNKNOWN`.

### Evaluate saved assessment records

`POST /api/triage/evaluate-from-records`

```json
{
  "patient_id": "patient UUID",
  "visit_id": "visit UUID",
  "assessment_id": "same assessment-session UUID used when saving observations"
}
```

The same `assessment_id` is required by `POST /api/triage/assessments`.

## Frontend handoff (not changed in this batch)

The frontend must generate one UUID when an assessment session begins (for example `crypto.randomUUID()`), keep it for that assessment, send it with every observation save, and send it to saved-record evaluation and save endpoints. A reassessment in the same visit receives a new UUID. Do not generate a new UUID for each observation POST.

## Verification

From `src/backend`:

```powershell
python -m compileall -q .
python -m pytest test_clinical_observation_contract_integration.py test_adult_iitt_input.py test_adult_iitt_rules.py test_triage_engine.py -q
python -m pytest test_clinical_release_readiness_service.py -q
git diff --check
```

Supabase route behaviour still requires a test environment with the migration applied and authenticated nurse/doctor accounts. The test module in this batch validates the history adapter and pregnancy input contract without requiring Supabase credentials.
'''

if __name__ == "__main__":
    main()
