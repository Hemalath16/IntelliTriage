"""One-shot installer for the IntelliTriage Nurse Workflow upgrade.

Run from the IntelliTriage repository root: python install.py
The installer backs up existing destination files before replacing them.
"""
from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = Path.cwd().resolve()

REQUIRED = [
    PROJECT_ROOT / "src/backend/app.py",
    PROJECT_ROOT / "src/frontend/src/App.jsx",
]

if not all(path.exists() for path in REQUIRED):
    print("ERROR: Run this installer from the IntelliTriage repository root.")
    print("Expected to find src/backend/app.py and src/frontend/src/App.jsx.")
    sys.exit(2)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup_root = PROJECT_ROOT / ".intellitriage_backups" / f"nurse_workflow_{stamp}"


def backup(path: Path) -> None:
    if path.exists():
        relative = path.relative_to(PROJECT_ROOT)
        destination = backup_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)


def patch_file(path: Path, transformer) -> None:
    original = path.read_text(encoding="utf-8")
    updated = transformer(original)
    if updated != original:
        backup(path)
        path.write_text(updated, encoding="utf-8", newline="\n")


# Copy the package src tree, preserving the repository structure.
source_tree = PACKAGE_ROOT / "src"
for source in source_tree.rglob("*"):
    if not source.is_file() or "__pycache__" in source.parts or source.suffix == ".pyc":
        continue
    relative = source.relative_to(PACKAGE_ROOT)
    destination = PROJECT_ROOT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    backup(destination)
    shutil.copy2(source, destination)
    print(f"Installed: {relative.as_posix()}")


def patch_backend_app(text: str) -> str:
    imports = [
        "from routes.nurse_dashboard import nurse_dashboard_bp",
        "from routes.doctor_availability import doctor_availability_bp",
        "from routes.doctor_routing import doctor_routing_bp",
    ]
    import_anchor = "app = Flask(__name__)"
    if import_anchor not in text:
        raise RuntimeError("Could not locate app = Flask(__name__) in backend app.py")
    for line in imports:
        if line not in text:
            text = text.replace(import_anchor, line + "\n\n" + import_anchor, 1)

    registrations = [
        "app.register_blueprint(nurse_dashboard_bp)",
        "app.register_blueprint(doctor_availability_bp)",
        "app.register_blueprint(doctor_routing_bp)",
    ]
    registration_anchor = "app.register_blueprint(nlp_bp)"
    if registration_anchor in text:
        for line in registrations:
            if line not in text:
                text = text.replace(registration_anchor, registration_anchor + "\n" + line, 1)
    else:
        marker = "if __name__ == \"__main__\":"
        if marker not in text:
            raise RuntimeError("Could not locate blueprint registration point in app.py")
        missing = [line for line in registrations if line not in text]
        text = text.replace(marker, "\n".join(missing) + "\n\n" + marker, 1)
    return text


backend_app = PROJECT_ROOT / "src/backend/app.py"
patch_file(backend_app, patch_backend_app)


def patch_frontend_app(text: str) -> str:
    import_lines = [
        'import NurseClinicalReview from "./pages/NurseClinicalReview";',
        'import DoctorAvailability from "./pages/DoctorAvailability";',
        'import AdminDoctorAvailability from "./pages/AdminDoctorAvailability";',
    ]
    route_lines = [
        '        <Route path="/nurse/clinical-review" element={<NurseClinicalReview />} />',
        '        <Route path="/doctor/availability" element={<DoctorAvailability />} />',
        '        <Route path="/admin/doctor-availability" element={<AdminRoute><AdminDoctorAvailability /></AdminRoute>} />',
    ]
    anchor = "export default function App()"
    if anchor not in text:
        raise RuntimeError("Could not locate App component in frontend App.jsx")
    for line in import_lines:
        if line not in text:
            text = text.replace(anchor, line + "\n" + anchor, 1)
    closing_match = re.search(r"</Routes>", text)
    if not closing_match:
        raise RuntimeError("Could not locate Routes closing tag in frontend App.jsx")
    missing_routes = [line for line in route_lines if line not in text]
    if missing_routes:
        insertion = "\n".join(missing_routes) + "\n"
        position = closing_match.start()
        text = text[:position] + insertion + text[position:]
    return text


frontend_app = PROJECT_ROOT / "src/frontend/src/App.jsx"
patch_file(frontend_app, patch_frontend_app)


def patch_visit_creation(text: str) -> str:
    # The existing login uses sessionStorage. VisitCreation previously looked
    # in localStorage, which could drop the bearer token for this workflow.
    pattern = re.compile(
        r"const accessToken\s*=\s*\n?\s*localStorage\.getItem\(\"access_token\"\)\s*\|\|\s*\n?\s*localStorage\.getItem\(\"accessToken\"\);",
        re.MULTILINE,
    )
    replacement = 'const accessToken = sessionStorage.getItem("intellitriage_access_token");'
    return pattern.sub(replacement, text)


visit_page = PROJECT_ROOT / "src/frontend/src/pages/VisitCreation.jsx"
if visit_page.exists():
    patch_file(visit_page, patch_visit_creation)



def patch_admin_dashboard(text: str) -> str:
    if "Doctor Availability" in text:
        return text
    line = '{ name: "Doctor Availability", icon: ShieldCheck, path: "/admin/doctor-availability" },'
    for anchor in ("const menu = [", "const menuItems = ["):
        if anchor in text:
            return text.replace(anchor, anchor + "\n  " + line, 1)
    return text


admin_dashboard = PROJECT_ROOT / "src/frontend/src/pages/dashboards/AdminDashboard.jsx"
if admin_dashboard.exists():
    patch_file(admin_dashboard, patch_admin_dashboard)

print("\nNurse workflow files installed.")
print(f"Backups: {backup_root if backup_root.exists() else 'No existing files needed backup'}")
print("Next: apply src/backend/migrations/20261211_nurse_routing_availability.sql in Supabase.")
print("Then install tzdata in the backend virtual environment and run the verification commands in README_NURSE_UPGRADE.md.")
