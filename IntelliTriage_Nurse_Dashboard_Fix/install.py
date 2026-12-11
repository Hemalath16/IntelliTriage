from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path


def find_project_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (
            (candidate / "src" / "backend" / "app.py").is_file()
            and (candidate / "src" / "frontend" / "package.json").is_file()
        ):
            return candidate
    raise FileNotFoundError(
        "Could not find the IntelliTriage repository root. Run this installer "
        "from the folder that contains both src/backend/app.py and src/frontend/package.json."
    )


def replace_once(text: str, old: str, new: str, description: str) -> str:
    count = text.count(old)
    if count == 1:
        return text.replace(old, new, 1)
    if count == 0 and new in text:
        return text
    raise RuntimeError(
        f"Could not safely apply the {description} change: expected one matching "
        f"source fragment, found {count}. No project files have been changed."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Install the IntelliTriage nurse dashboard and visit navigation fix.")
    parser.add_argument("--project", type=Path, help="Optional IntelliTriage repository root.")
    args = parser.parse_args()

    package_dir = Path(__file__).resolve().parent
    project_root = args.project.resolve() if args.project else find_project_root(Path.cwd().resolve())

    if not (project_root / "src" / "backend" / "app.py").is_file():
        raise FileNotFoundError(f"Not an IntelliTriage backend root: {project_root}")
    if not (project_root / "src" / "frontend" / "package.json").is_file():
        raise FileNotFoundError(f"Not an IntelliTriage frontend root: {project_root}")

    replacements = {
        "src/backend/routes/nurse_dashboard.py": package_dir / "src/backend/routes/nurse_dashboard.py",
        "src/frontend/src/pages/VisitCreation.jsx": package_dir / "src/frontend/src/pages/VisitCreation.jsx",
        "src/frontend/src/pages/VisitCreation.css": package_dir / "src/frontend/src/pages/VisitCreation.css",
    }

    targets = {relative: project_root / relative for relative in replacements}
    dashboard_path = project_root / "src/frontend/src/pages/dashboards/NurseDashboard.jsx"
    dashboard_css_path = project_root / "src/frontend/src/pages/dashboards/NurseDashboard.css"

    for relative, source in replacements.items():
        if not source.is_file():
            raise FileNotFoundError(f"Package file is missing: {source}")
        if not targets[relative].is_file():
            raise FileNotFoundError(f"Project file is missing: {targets[relative]}")
    if not dashboard_path.is_file() or not dashboard_css_path.is_file():
        raise FileNotFoundError("The nurse dashboard component or stylesheet is missing from the project.")

    # Prepare all text changes before writing any file. This prevents partial installs.
    dashboard_text = dashboard_path.read_text(encoding="utf-8")
    dashboard_text = replace_once(
        dashboard_text,
        '{ name: "Create Visit", icon: CalendarDays, path: "/registered-patients" },',
        '{ name: "Create Visit", icon: CalendarDays, path: "/create-visit" },',
        "nurse sidebar Create Visit route",
    )
    dashboard_text = replace_once(
        dashboard_text,
        '[CalendarDays, "Create Visit", "Choose a patient to start a visit", "/registered-patients"],',
        '[CalendarDays, "Create Visit", "Choose a patient to start a visit", "/create-visit"],',
        "nurse quick-action Create Visit route",
    )

    if 'const [warnings, setWarnings] = useState([]);' not in dashboard_text:
        dashboard_text = replace_once(
            dashboard_text,
            '  const [error, setError] = useState("");',
            '  const [error, setError] = useState("");\n  const [warnings, setWarnings] = useState([]);',
            "nurse dashboard warning state",
        )
    if 'setWarnings(Array.isArray(result.warnings) ? result.warnings : []);' not in dashboard_text:
        dashboard_text = replace_once(
            dashboard_text,
            '      setDoctors(result.doctors || []);',
            '      setDoctors(result.doctors || []);\n      setWarnings(Array.isArray(result.warnings) ? result.warnings : []);',
            "nurse dashboard API warnings",
        )
    warning_markup = '''      {warnings.map((warning, index) => (
        <div className="nurse-alert nurse-alert-warning" key={`nurse-warning-${index}`} role="status">
          <ShieldAlert size={19} />
          <span>{warning}</span>
        </div>
      ))}

'''
    if 'className="nurse-alert nurse-alert-warning"' not in dashboard_text:
        dashboard_text = replace_once(
            dashboard_text,
            '      <section className="nurse-metrics">',
            warning_markup + '      <section className="nurse-metrics">',
            "nurse dashboard warning display",
        )

    dashboard_css = dashboard_css_path.read_text(encoding="utf-8")
    warning_css = '\n.nurse-alert-warning{border-color:#ead8a7;background:#fff9e9;color:#87621f}.nurse-alert-warning svg{flex-shrink:0}\n'
    if ".nurse-alert-warning" not in dashboard_css:
        dashboard_css += warning_css

    # Validate the replacement source before touching the repository.
    visit_source = replacements["src/frontend/src/pages/VisitCreation.jsx"].read_text(encoding="utf-8")
    if "<<<<<<<" in visit_source or ">>>>>>>" in visit_source:
        raise RuntimeError("The replacement VisitCreation.jsx unexpectedly contains merge-conflict markers.")
    if 'navigate("/api/nurse/patients"' in visit_source:
        raise RuntimeError("Unexpected patient picker route in VisitCreation.jsx.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = project_root / ".intellitriage_backups" / f"nurse_dashboard_fix_{timestamp}"
    changed_paths = list(targets.values()) + [dashboard_path, dashboard_css_path]

    backup_dir.mkdir(parents=True, exist_ok=False)
    for target in changed_paths:
        relative = target.relative_to(project_root)
        backup_target = backup_dir / relative
        backup_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup_target)

    try:
        for relative, source in replacements.items():
            shutil.copy2(source, targets[relative])
        dashboard_path.write_text(dashboard_text, encoding="utf-8")
        dashboard_css_path.write_text(dashboard_css, encoding="utf-8")
    except Exception:
        # Restore all target files if an unexpected write error occurs.
        for target in changed_paths:
            relative = target.relative_to(project_root)
            backup_target = backup_dir / relative
            if backup_target.exists():
                shutil.copy2(backup_target, target)
        raise

    print("\nIntelliTriage nurse dashboard fix installed.")
    print(f"Project: {project_root}")
    print(f"Backup:  {backup_dir}")
    print("Updated files:")
    for target in changed_paths:
        print(f"  - {target.relative_to(project_root)}")
    print("\nNext: run the backend compile/tests and the frontend build from the README.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"INSTALLATION FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
