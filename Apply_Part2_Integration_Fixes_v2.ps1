$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = (Get-Location).Path
$ExpectedBranch = 'part2/fix-nurse-doctor-workflow-20261216'
$ExpectedBase = 'badce5961922c8f7e768fabdeb5984259548d462'

if (-not (Test-Path (Join-Path $ProjectRoot 'src\backend\app.py'))) {
    throw 'Run this script from D:\IntelliTriage (the IntelliTriage project root). No files changed.'
}
$branch = (git -C $ProjectRoot branch --show-current).Trim()
if ($branch -ne $ExpectedBranch) { throw "Expected branch '$ExpectedBranch'; found '$branch'. No files changed." }
$base = (git -C $ProjectRoot merge-base HEAD $ExpectedBase 2>$null).Trim()
if (-not $base) { throw 'Could not verify the expected main baseline. No files changed.' }

$doctorRoutingPath = Join-Path $ProjectRoot 'src\backend\routes\doctor_routing.py'
$mlPredictionPath = Join-Path $ProjectRoot 'src\backend\routes\ml_demo_prediction.py'
foreach ($path in @($doctorRoutingPath, $mlPredictionPath)) {
    if (-not (Test-Path $path)) { throw "Required source file missing: $path. No files changed." }
}

function Read-NormalizedFile([string]$Path) {
    $raw = [System.IO.File]::ReadAllText($Path)
    $newline = if ($raw.Contains("`r`n")) { "`r`n" } else { "`n" }
    return [pscustomobject]@{ Text = $raw.Replace("`r`n", "`n"); Newline = $newline }
}
function Replace-Once([string]$Text, [string]$Old, [string]$New, [string]$Label) {
    $count = ([regex]::Matches($Text, [regex]::Escape($Old))).Count
    if ($count -ne 1) { throw "Expected exactly one source match for '$Label'; found $count. No files changed." }
    return $Text.Replace($Old, $New)
}
function Replace-RegexOnce([string]$Text, [string]$Pattern, [string]$Replacement, [string]$Label) {
    $options = [System.Text.RegularExpressions.RegexOptions]::Multiline -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
    $count = ([regex]::Matches($Text, $Pattern, $options)).Count
    if ($count -ne 1) { throw "Expected exactly one source block for '$Label'; found $count. No files changed." }
    return [regex]::Replace($Text, $Pattern, $Replacement, $options)
}

$dr = Read-NormalizedFile $doctorRoutingPath
$ml = Read-NormalizedFile $mlPredictionPath
$drText = $dr.Text
$mlText = $ml.Text

# Guard: the previous workflow patch must already be present.
if ($drText -match '@doctor_routing_bp\.post\("/api/doctor/clinical-routes"\)') {
    throw 'The duplicate clinical-route handler is still present. Run the first workflow patch first. No files changed.'
}
if (-not $drText.Contains('latest_prediction_rows')) { throw 'Prediction-bound assignment validation is missing. No files changed.' }
if (-not $mlText.Contains('A clinician-confirmed diagnosis is required for every feedback record')) {
    throw 'The first feedback-validation patch is missing. No files changed.'
}

# 1. Split nurse recommendations by BOTH speciality and department.
if (-not $drText.Contains('group_key = f"{speciality.casefold()}::{department.casefold()}"')) {
    $oldGroup = @'
            # Consolidate by speciality, even when approved mappings use
            # different department labels for that same speciality.
            group_key = speciality.casefold()
            group = group_store.setdefault(group_key, {
                "department": None,
                "departments": [],
'@
    $oldGroup = $oldGroup.Trim("`r", "`n")
    $newGroup = @'
            # Keep each approved speciality + department pair separate.
            # Assignment creation intentionally rejects groups that span departments.
            group_key = f"{speciality.casefold()}::{department.casefold()}"
            group = group_store.setdefault(group_key, {
                "department": department,
                "departments": [department],
'@
    $newGroup = $newGroup.Trim("`r", "`n")
    $drText = Replace-Once $drText $oldGroup $newGroup 'speciality-department recommendation grouping'
}
$oldSort = 'groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold()))'
$newSort = 'groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold(), item["department"].casefold()))'
if (-not $drText.Contains($newSort)) {
    $drText = Replace-Once $drText $oldSort $newSort 'stable speciality-department sorting'
}

# 2. Add only basic visit/referral details to the doctor assignment inbox.
if (-not $drText.Contains('visit_summary = visit_map.get(str(record.get("visit_id")), {})')) {
    $oldPatientAttach = @'
        for record in records:
            record["patient"] = patient_map.get(str(record.get("patient_id")), {})

        # Dashboard urgency counts come ONLY from saved triage_assessments.
'@
    $oldPatientAttach = $oldPatientAttach.Trim("`r", "`n")
    $newPatientAttach = @'
        visit_ids = sorted({str(row["visit_id"]) for row in records if row.get("visit_id")})
        visit_map = {}
        if visit_ids:
            visit_result = (
                client.table("visits")
                .select("id, patient_id, chief_complaint, visit_type, created_at")
                .in_("id", visit_ids)
                .execute()
            )
            visit_map = {str(row["id"]): row for row in (visit_result.data or [])}

        for record in records:
            record["patient"] = patient_map.get(str(record.get("patient_id")), {})
            visit_summary = visit_map.get(str(record.get("visit_id")), {})
            # Return only basic referral context for REQUESTED assignments.
            # Full clinical information remains behind the acceptance gate.
            if str(visit_summary.get("patient_id")) == str(record.get("patient_id")):
                record["visit"] = visit_summary
            else:
                record["visit"] = {}

        # Dashboard urgency counts come ONLY from saved triage_assessments.
'@
    $newPatientAttach = $newPatientAttach.Trim("`r", "`n")
    $drText = Replace-Once $drText $oldPatientAttach $newPatientAttach 'basic visit summary in doctor assignment inbox'
}

# 3. Return all feedback rows to nurse history, keeping the old latest-feedback field.
# Replace the whole feedback aggregation/row-enrichment block. This avoids brittle
# matching of a particular .select(...) line and tolerates harmless formatting changes.
if (-not $mlText.Contains('row["doctor_feedback_history"] = history')) {
    $feedbackBlockPattern = '(?ms)^        feedback_by_prediction\s*=\s*\{\}\s*\n.*?(?=^        return jsonify\(\{"predictions": rows, "count": len\(rows\)\}\), 200\))'
    $newFeedbackBlock = @'
        feedback_history_by_prediction = {}
        if result_ids:
            feedback_rows = (
                admin.table("disease_prediction_feedback")
                .select("prediction_result_id, feedback_status, confirmed_diagnosis, feedback_notes, assignment_id, created_at")
                .in_("prediction_result_id", result_ids)
                .order("created_at", desc=True)
                .execute()
                .data
                or []
            )
            for item in feedback_rows:
                feedback_history_by_prediction.setdefault(
                    str(item["prediction_result_id"]), []
                ).append(item)

        for row in rows:
            row["patient"] = patients.get(str(row.get("patient_id")), {})
            row["visit"] = visits.get(str(row.get("visit_id")), {})
            history = feedback_history_by_prediction.get(str(row["id"]), [])
            row["doctor_feedback_history"] = history
            # Backward-compatible latest-feedback field for the current nurse UI.
            row["doctor_feedback"] = history[0] if history else None

'@
    $mlText = Replace-RegexOnce $mlText $feedbackBlockPattern $newFeedbackBlock 'nurse feedback history aggregation and response'
}

# Validate all intended changes before writing any file.
if (-not $drText.Contains('group_key = f"{speciality.casefold()}::{department.casefold()}"')) { throw 'Speciality/department group key validation failed. No files changed.' }
if (-not $drText.Contains('visit_summary = visit_map.get(str(record.get("visit_id")), {})')) { throw 'Doctor inbox referral-summary validation failed. No files changed.' }
if (-not $mlText.Contains('row["doctor_feedback_history"] = history')) { throw 'Nurse feedback-history response validation failed. No files changed.' }

# Make timestamped backups, then write the two files.
$backupDir = Join-Path $env:TEMP ("IntelliTriage_Part2_Integration_Backup_{0}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
Copy-Item $doctorRoutingPath (Join-Path $backupDir 'doctor_routing.py')
Copy-Item $mlPredictionPath (Join-Path $backupDir 'ml_demo_prediction.py')
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($doctorRoutingPath, $drText.Replace("`n", $dr.Newline), $utf8NoBom)
[System.IO.File]::WriteAllText($mlPredictionPath, $mlText.Replace("`n", $ml.Newline), $utf8NoBom)

Write-Host 'PART 2 INTEGRATION PATCH APPLIED.' -ForegroundColor Green
Write-Host "Backup directory: $backupDir"
Write-Host 'Updated: doctor recommendation grouping; basic doctor referral summary; full nurse feedback history.'
Write-Host 'No database migration is required for these API changes.'

# Validate Python syntax and Flask route registration.
$python = Join-Path $ProjectRoot 'src\backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Backend Python not found at $python. Files were written and backed up at $backupDir." }
Push-Location (Join-Path $ProjectRoot 'src\backend')
try {
    & $python -m py_compile 'routes\doctor_routing.py' 'routes\ml_demo_prediction.py'
    if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed. Use the backup directory to restore the two files.' }
    & $python -c "import app; matches=[(r.rule, r.endpoint) for r in app.app.url_map.iter_rules() if r.rule == '/api/doctor/clinical-routes' and 'POST' in r.methods]; print('Clinical mapping POST routes:', matches); assert len(matches) == 1"
    if ($LASTEXITCODE -ne 0) { throw 'Flask route check failed. Use the backup directory to restore the two files.' }
}
finally { Pop-Location }
Write-Host 'Python syntax and Flask route checks passed.' -ForegroundColor Green
