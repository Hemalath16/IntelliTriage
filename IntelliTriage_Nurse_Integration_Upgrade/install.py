from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path


PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
PAYLOAD_DIR = PACKAGE_DIR / "src"

REPLACEMENTS = [
    "frontend/src/pages/dashboards/NurseDashboard.jsx",
    "frontend/src/pages/dashboards/NurseDashboard.css",
    "frontend/src/pages/NurseClinicalReview.jsx",
    "frontend/src/pages/NurseClinicalReview.css",
    "frontend/src/pages/DoctorAvailability.jsx",
    "frontend/src/pages/DoctorAvailability.css",
    "frontend/src/pages/MedicalHistory.jsx",
    "frontend/src/pages/MedicalHistory.css",
    "frontend/src/pages/NurseFormsTypography.css",
    "backend/migrations/20261211_doctor_schedule_weekday_convention.sql",
    "backend/migrations/20261211_doctor_assignment_active_guard.sql",
]

PATCHED_FILES = [
    "backend/routes/doctor_routing.py",
    "backend/routes/nurse_dashboard.py",
    "backend/migrations/20261211_nurse_routing_availability.sql",
    "frontend/src/pages/VisitCreation.jsx",
    "frontend/src/pages/SymptomAssessment.jsx",
    "frontend/src/pages/VitalSigns.jsx",
]


def fail(message: str) -> None:
    raise SystemExit(f"INSTALLATION STOPPED: {message}")


def backup_files(relative_paths: list[str]) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_root = PROJECT_ROOT / ".intellitriage_backups" / f"nurse_upgrade_{stamp}"
    backup_root.mkdir(parents=True, exist_ok=True)
    for relative in relative_paths:
        source = PROJECT_ROOT / "src" / relative
        if source.exists():
            destination = backup_root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    return backup_root


def ensure_project_layout() -> None:
    required = [
        PROJECT_ROOT / "src" / "backend" / "app.py",
        PROJECT_ROOT / "src" / "frontend" / "package.json",
        PROJECT_ROOT / "src" / "frontend" / "src" / "App.jsx",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        fail(
            "Extract this ZIP into the IntelliTriage repository root. Missing: "
            + ", ".join(missing)
        )

    app_text = (PROJECT_ROOT / "src/backend/app.py").read_text(encoding="utf-8")
    required_backend = [
        "from routes.nurse_dashboard import nurse_dashboard_bp",
        "from routes.doctor_availability import doctor_availability_bp",
        "from routes.doctor_routing import doctor_routing_bp",
        "app.register_blueprint(nurse_dashboard_bp)",
        "app.register_blueprint(doctor_availability_bp)",
        "app.register_blueprint(doctor_routing_bp)",
    ]
    missing_backend = [item for item in required_backend if item not in app_text]
    if missing_backend:
        fail(
            "The repository app.py is missing existing nurse/availability blueprints: "
            + "; ".join(missing_backend)
            + ". This package does not replace app.py because your current main branch already registers these routes."
        )

    app_front = (PROJECT_ROOT / "src/frontend/src/App.jsx").read_text(encoding="utf-8")
    required_front = [
        'import NurseClinicalReview from "./pages/NurseClinicalReview";',
        'import DoctorAvailability from "./pages/DoctorAvailability";',
        'path="/nurse/clinical-review"',
        'path="/doctor/availability"',
    ]
    missing_front = [item for item in required_front if item not in app_front]
    if missing_front:
        fail(
            "The current App.jsx is missing nurse/doctor availability route registrations: "
            + "; ".join(missing_front)
            + ". Add those imports/routes before installing this package."
        )


def add_css_import(relative_path: str, import_line: str, css_name: str) -> None:
    path = PROJECT_ROOT / "src" / relative_path
    text = path.read_text(encoding="utf-8")
    if import_line in text:
        return
    marker = f'import "./{css_name}";'
    if marker not in text:
        fail(f"Could not find {marker} in {relative_path}; no import was added.")
    text = text.replace(marker, marker + "\n" + import_line, 1)
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    ensure_project_layout()

    all_touched = list(dict.fromkeys(REPLACEMENTS + PATCHED_FILES))
    backup_root = backup_files(all_touched)

    # Full replacements: page components and their corresponding complete stylesheets.
    for relative in REPLACEMENTS:
        source = PAYLOAD_DIR / relative
        destination = PROJECT_ROOT / "src" / relative
        if not source.exists():
            fail(f"Package payload is missing {source}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    # Patch current repository files without replacing unrelated backend modules.
    sys.path.insert(0, str(PACKAGE_DIR / "scripts"))
    from apply_backend_safety_patch import (
        patch_doctor_routing,
        patch_nurse_dashboard_directory_status,
        fix_visit_creation_conflict,
        fix_schedule_weekday_comment,
    )

    patch_doctor_routing(PROJECT_ROOT / "src/backend/routes/doctor_routing.py")
    patch_nurse_dashboard_directory_status(
        PROJECT_ROOT / "src/backend/routes/nurse_dashboard.py"
    )
    fix_schedule_weekday_comment(
        PROJECT_ROOT / "src/backend/migrations/20261211_nurse_routing_availability.sql"
    )
    fix_visit_creation_conflict(PROJECT_ROOT / "src/frontend/src/pages/VisitCreation.jsx")

    add_css_import(
        "frontend/src/pages/SymptomAssessment.jsx",
        'import "./NurseFormsTypography.css";',
        "SymptomAssessment.css",
    )
    add_css_import(
        "frontend/src/pages/VitalSigns.jsx",
        'import "./NurseFormsTypography.css";',
        "VitalSigns.css",
    )

    # Reject any remaining merge-conflict markers in files this package owns or patches.
    conflict_check = [
        "frontend/src/pages/VisitCreation.jsx",
        "frontend/src/pages/dashboards/NurseDashboard.jsx",
        "frontend/src/pages/NurseClinicalReview.jsx",
        "frontend/src/pages/DoctorAvailability.jsx",
        "frontend/src/pages/MedicalHistory.jsx",
    ]
    for relative in conflict_check:
        content = (PROJECT_ROOT / "src" / relative).read_text(encoding="utf-8")
        if "<<<<<<<" in content or ">>>>>>>" in content:
            fail(f"Merge-conflict markers remain in src/{relative}. Inspect the file before running the app.")

    manifest = {
        "package": "IntelliTriage Nurse Integration Upgrade",
        "installed_at": datetime.now().isoformat(timespec="seconds"),
        "backup_directory": str(backup_root),
        "full_replacements": REPLACEMENTS,
        "patched_existing_files": PATCHED_FILES,
    }
    manifest_path = PROJECT_ROOT / ".intellitriage_nurse_upgrade_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("\nIntelliTriage Nurse integration upgrade installed successfully.")
    print(f"Backup created at: {backup_root}")
    print("\nFull replacement files installed:")
    for item in REPLACEMENTS:
        print(f"  - src/{item}")
    print("\nExisting files patched safely:")
    for item in PATCHED_FILES:
        print(f"  - src/{item}")
    print("\nNo app.py, nurse.py, triage.py, staff.py, authentication module or clinical rules were replaced.")
    print("No new SQL tables are created by this upgrade.")
    print("Execute src/backend/migrations/20261211_doctor_assignment_active_guard.sql in Supabase to enforce one active assignment per doctor.")
    print("The weekday-comment migration is optional documentation only.")


if __name__ == "__main__":
    main()
