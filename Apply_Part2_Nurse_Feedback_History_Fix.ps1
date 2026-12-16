$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = (Get-Location).Path
$ExpectedBranch = 'part2/fix-nurse-doctor-workflow-20261216'
$Python = Join-Path $ProjectRoot 'src\backend\.venv\Scripts\python.exe'
$Target = Join-Path $ProjectRoot 'src\backend\routes\ml_demo_prediction.py'

if (-not (Test-Path (Join-Path $ProjectRoot 'src\backend\app.py'))) {
    throw 'Run this script from D:\IntelliTriage. No files changed.'
}
if ((git -C $ProjectRoot branch --show-current).Trim() -ne $ExpectedBranch) {
    throw "Switch to $ExpectedBranch first. No files changed."
}
if (-not (Test-Path $Python)) { throw "Backend virtual environment not found: $Python. No files changed." }
if (-not (Test-Path $Target)) { throw 'ml_demo_prediction.py not found. No files changed.' }

$PythonScript = @'
from pathlib import Path
import os
import shutil
import subprocess
import sys
from datetime import datetime

root = Path.cwd()
target = root / "src" / "backend" / "routes" / "ml_demo_prediction.py"
text = target.read_text(encoding="utf-8-sig")

function_start = text.find("def list_nurse_ml_predictions():")
if function_start < 0:
    raise SystemExit("Could not find list_nurse_ml_predictions(). No files changed.")

start_marker = "        feedback_by_prediction = {}"
start = text.find(start_marker, function_start)
if start < 0:
    if 'row["doctor_feedback_history"]' in text:
        print("Nurse feedback history is already implemented. No changes needed.")
        raise SystemExit(0)
    raise SystemExit("Could not find the feedback aggregation block in nurse prediction history. No files changed.")

return_marker = '        return jsonify({"predictions": rows, "count": len(rows)}), 200'
end = text.find(return_marker, start)
if end < 0:
    raise SystemExit("Could not locate the nurse prediction history response after the feedback block. No files changed.")

# Avoid replacing code belonging to a different route/function.
next_route = text.find("@ml_demo_prediction_bp.", function_start + 1)
if next_route >= 0 and end > next_route:
    raise SystemExit("Nurse feedback block crossed a route boundary. No files changed.")

replacement = '''        feedback_history_by_prediction = {}
        if result_ids:
            feedback_rows = (
                admin.table("disease_prediction_feedback")
                .select(
                    "prediction_result_id, feedback_status, confirmed_diagnosis, "
                    "feedback_notes, assignment_id, doctor_user_id, created_at"
                )
                .in_("prediction_result_id", result_ids)
                .order("created_at", desc=True)
                .execute()
                .data
                or []
            )
            for item in feedback_rows:
                prediction_key = str(item["prediction_result_id"])
                feedback_history_by_prediction.setdefault(prediction_key, []).append(item)

        for row in rows:
            row["patient"] = patients.get(str(row.get("patient_id")), {})
            row["visit"] = visits.get(str(row.get("visit_id")), {})
            history = feedback_history_by_prediction.get(str(row["id"]), [])
            row["doctor_feedback_history"] = history
            # Backward-compatible latest-feedback field for existing nurse UI.
            row["doctor_feedback"] = history[0] if history else None

'''

updated = text[:start] + replacement + text[end:]
if 'row["doctor_feedback_history"] = history' not in updated:
    raise SystemExit("Feedback history response validation failed. No files changed.")
if updated.count('row["doctor_feedback_history"] = history') != 1:
    raise SystemExit("Unexpected number of feedback history assignments. No files changed.")

backup_dir = Path(os.environ.get("TEMP", str(root / "tmp"))) / ("IntelliTriage_Part2_Feedback_Backup_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
backup_dir.mkdir(parents=True, exist_ok=False)
backup = backup_dir / target.name
shutil.copy2(target, backup)

# Preserve CRLF when the source uses it; otherwise retain LF.
newline = "\r\n" if "\r\n" in text else "\n"
updated_to_write = updated.replace("\r\n", "\n").replace("\n", newline)
temp_file = target.with_suffix(target.suffix + ".part2tmp")
try:
    temp_file.write_text(updated_to_write, encoding="utf-8", newline="")
    os.replace(temp_file, target)

    backend = root / "src" / "backend"
    compile_result = subprocess.run(
        [sys.executable, "-m", "py_compile", str(target.relative_to(backend))],
        cwd=backend,
        capture_output=True,
        text=True,
    )
    if compile_result.returncode != 0:
        raise RuntimeError("Python compile failed: " + compile_result.stderr)

    # Import the Flask app and verify the nurse history endpoint is registered.
    route_check = subprocess.run(
        [sys.executable, "-c", "import app; matches=[r.rule for r in app.app.url_map.iter_rules() if r.rule == '/api/nurse/dashboard/ml-predictions']; print('Nurse prediction history routes:', matches); assert len(matches) == 1"],
        cwd=backend,
        capture_output=True,
        text=True,
    )
    if route_check.returncode != 0:
        raise RuntimeError("Flask route check failed: " + route_check.stderr + route_check.stdout)
except Exception as exc:
    shutil.copy2(backup, target)
    if temp_file.exists():
        temp_file.unlink()
    raise SystemExit(str(exc) + " Original file restored from backup: " + str(backup))

print("PART 2 NURSE FEEDBACK HISTORY FIX APPLIED.")
print("Nurse history now returns doctor_feedback_history (all feedback rows, newest first).")
print("Backward-compatible doctor_feedback field retained (latest row).")
print("Backup directory: " + str(backup_dir))
print(compile_result.stdout.strip() or "Python syntax check passed.")
print(route_check.stdout.strip())
'@

$TempScript = Join-Path $env:TEMP ("intellitriage_feedback_history_{0}.py" -f ([guid]::NewGuid().ToString('N')))
[System.IO.File]::WriteAllText($TempScript, $PythonScript, [System.Text.UTF8Encoding]::new($false))
try {
    Push-Location $ProjectRoot
    try {
        & $Python $TempScript
        if ($LASTEXITCODE -ne 0) { throw 'Feedback history patch failed. Review the message above.' }
    }
    finally { Pop-Location }
}
finally {
    if (Test-Path $TempScript) { Remove-Item $TempScript -Force }
}
