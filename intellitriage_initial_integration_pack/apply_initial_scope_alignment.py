"""Apply the agreed initial-release scope correction for IntelliTriage.

Run this script from the IntelliTriage repository root. It updates only:
- src/backend/services/clinical_release_readiness_service.py
- src/backend/test_clinical_release_readiness_service.py

The script validates all expected source fragments before writing anything.
It keeps nurse feedback as a future feature and does not alter doctor feedback,
triage evaluation logic, or clinical classification settings.
"""

from pathlib import Path
import sys


ROOT = Path.cwd()

CHANGES = {
    Path("src/backend/services/clinical_release_readiness_service.py"): [
        (
            '    "department_mapping": "Department and speciality mapping review",\n'
            '    "nurse_feedback_workflow": "Nurse feedback workflow review",\n'
            '    "clinical_supervisor_signoff": "Clinical supervisor sign-off",\n',
            '    "department_mapping": "Department and speciality mapping review",\n'
            '    "clinical_supervisor_signoff": "Clinical supervisor sign-off",\n',
        ),
    ],
    Path("src/backend/test_clinical_release_readiness_service.py"): [
        (
            '        "department_mapping": dict(approval),\n'
            '        "nurse_feedback_workflow": dict(approval),\n'
            '        "clinical_supervisor_signoff": dict(approval),\n',
            '        "department_mapping": dict(approval),\n'
            '        "clinical_supervisor_signoff": dict(approval),\n',
        ),
        (
            '            "department_mapping",\n'
            '            "nurse_feedback_workflow",\n'
            '            "clinical_supervisor_signoff",\n',
            '            "department_mapping",\n'
            '            "clinical_supervisor_signoff",\n',
        ),
        (
            '    def test_nurse_feedback_is_not_clinical_approval(self):\n'
            '        result = evaluate_clinical_release_readiness(\n'
            '            complete_evidence()\n'
            '        )\n'
            '\n'
            '        self.assertFalse(\n'
            '            result["nurse_feedback_used_as_clinical_approval"]\n'
            '        )\n',
            '    def test_nurse_feedback_is_future_scope_not_a_release_gate(self):\n'
            '        evidence = complete_evidence()\n'
            '        evidence["nurse_feedback_workflow"] = {"status": "PENDING"}\n'
            '\n'
            '        result = evaluate_clinical_release_readiness(evidence)\n'
            '\n'
            '        self.assertNotIn("nurse_feedback_workflow", result["gates"])\n'
            '        self.assertNotIn(\n'
            '            "nurse_feedback_workflow",\n'
            '            {blocker["gate"] for blocker in result["blockers"]},\n'
            '        )\n'
            '        self.assertFalse(\n'
            '            result["nurse_feedback_used_as_clinical_approval"]\n'
            '        )\n',
        ),
    ],
}


def main() -> int:
    staged = {}
    already_applied = []

    for relative_path, replacements in CHANGES.items():
        path = ROOT / relative_path
        if not path.is_file():
            print(f"ERROR: Required file not found: {relative_path}")
            return 1

        raw_content = path.read_bytes().decode("utf-8")
        newline = "\r\n" if "\r\n" in raw_content else "\n"
        content = raw_content.replace("\r\n", "\n")
        updated = content

        for old, new in replacements:
            occurrences = updated.count(old)
            if occurrences == 1:
                updated = updated.replace(old, new, 1)
            elif occurrences == 0 and new in updated:
                already_applied.append(str(relative_path))
            else:
                print(
                    "ERROR: Source does not match the reviewed main-branch "
                    f"version in {relative_path}. Found {occurrences} copies "
                    "of the expected original block. No files were changed."
                )
                return 1

        staged[path] = updated

    changed = []
    for path, updated in staged.items():
        current_raw = path.read_bytes().decode("utf-8")
        current = current_raw.replace("\r\n", "\n")
        if current != updated:
            newline = "\r\n" if "\r\n" in current_raw else "\n"
            path.write_bytes(updated.replace("\n", newline).encode("utf-8"))
            changed.append(str(path.relative_to(ROOT)))

    print("Initial integration scope alignment applied.")
    if changed:
        print("Updated files:")
        for item in changed:
            print(f"  - {item}")
    else:
        print("No changes needed; the scope alignment is already present.")

    print("Nurse feedback remains future scope; doctor feedback is unchanged.")
    print("Automated clinical classification remains disabled.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
