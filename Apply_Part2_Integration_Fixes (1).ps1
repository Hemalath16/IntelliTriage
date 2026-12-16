$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = (Get-Location).Path
$ExpectedBranch = 'part2/fix-nurse-doctor-workflow-20261216'
$ExpectedBase = 'badce5961922c8f7e768fabdeb5984259548d462'

if (-not (Test-Path (Join-Path $ProjectRoot 'src\backend\app.py'))) {
    throw 'Run this script from the IntelliTriage project root.'
}
$branch = (git -C $ProjectRoot branch --show-current).Trim()
if ($branch -ne $ExpectedBranch) { throw "Expected branch '$ExpectedBranch'; found '$branch'. No changes made." }
$base = (git -C $ProjectRoot merge-base HEAD $ExpectedBase 2>$null).Trim()
if (-not $base) { throw 'Could not verify the expected main baseline. No changes made.' }

$doctorRoutingPath = Join-Path $ProjectRoot 'src\backend\routes\doctor_routing.py'
$mlPredictionPath = Join-Path $ProjectRoot 'src\backend\routes\ml_demo_prediction.py'
foreach ($p in @($doctorRoutingPath, $mlPredictionPath)) {
    if (-not (Test-Path $p)) { throw "Required file missing: $p" }
}

function Read-File([string]$Path) {
    $raw = [System.IO.File]::ReadAllText($Path)
    $newline = if ($raw.Contains("`r`n")) { "`r`n" } else { "`n" }
    return [pscustomobject]@{ Text = $raw.Replace("`r`n", "`n"); Newline = $newline }
}
function Replace-Once([string]$Text, [string]$Old, [string]$New, [string]$Label) {
    $count = ([regex]::Matches($Text, [regex]::Escape($Old))).Count
    if ($count -ne 1) { throw "Expected exactly one match for '$Label'; found $count. No files have been written." }
    return $Text.Replace($Old, $New)
}

$dr = Read-File $doctorRoutingPath
$ml = Read-File $mlPredictionPath

# Verify the first workflow patch is already present before layering this patch.
if ($dr.Text -match '@doctor_routing_bp\.post\("/api/doctor/clinical-routes"\)') {
    throw 'Duplicate clinical-route handler is still present in doctor_routing.py. Apply/verify the first workflow patch before continuing.'
}
if (-not $dr.Text.Contains('latest_prediction_rows')) { throw 'Prediction-bound assignment validation is missing. No changes made.' }
if (-not $ml.Text.Contains('A clinician-confirmed diagnosis is required for every feedback record')) { throw 'Feedback validation patch is missing. No changes made.' }

# 1. Split batch recommendation groups by speciality AND department.
# This ensures each returned group is assignable and cannot contain mixed departments.
$oldGroup = @'
            # Consolidate by speciality, even when approved mappings use
            # different department labels for that same speciality.
            group_key = speciality.casefold()
            group = group_store.setdefault(group_key, {
                "department": None,
                "departments": [],
'@
$newGroup = @'
            # Keep each approved speciality + department pair separate.
            # Assignment creation intentionally rejects groups that span departments.
            group_key = f"{speciality.casefold()}::{department.casefold()}"
            group = group_store.setdefault(group_key, {
                "department": department,
                "departments": [department],
'@
$drText = Replace-Once $dr.Text $oldGroup.Trim("`r", "`n") $newGroup.Trim("`r", "`n") 'speciality-department recommendation grouping'

$oldSort = 'groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold()))'
$newSort = 'groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold(), item["department"].casefold()))'
$drText = Replace-Once $drText $oldSort $newSort 'stable speciality-department sorting'

# 2. Add limited visit referral information to the assignment inbox response.
# This is not the clinical record and is safe for REQUESTED status.
$oldPatientAttach = @'
        for record in records:
            record["patient"] = patient_map.get(str(record.get("patient_id")), {})

        # Dashboard urgency counts COME ONLY from saved triage_assessments.
'@
# Use the exact source comment from this repository version (ONLY, not COME ONLY).
$oldPatientAttach = @'
        for record in records:
            record["patient"] = patient_map.get(str(record.get("patient_id")), {})

        # Dashboard urgency counts come ONLY from saved triage_assessments.
'@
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
$drText = Replace-Once $drText $oldPatientAttach.Trim("`r", "`n") $newPatientAttach.Trim("`r", "`n") 'basic visit summary in doctor assignment inbox'

# 3. Return the complete feedback history to the nurse, retaining doctor_feedback for old UI compatibility.
$oldFeedbackQuery = '.select("prediction_result_id, feedback_status, confirmed_diagnosis, created_at")'
$newFeedbackQuery = '.select("prediction_result_id, feedback_status, confirmed_diagnosis, feedback_notes, assignment_id, created_at")'
$mlText = Replace-Once $ml.Text $oldFeedbackQuery $newFeedbackQuery 'nurse feedback history query fields'

$oldFeedbackMap = @'
        feedback_by_prediction = {}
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
                feedback_by_prediction.setdefault(str(item["prediction_result_id"]), item)

        for row in rows:
            row["patient"] = patients.get(str(row.get("patient_id")), {})
            row["visit"] = visits.get(str(row.get("visit_id")), {})
            row["doctor_feedback"] = feedback_by_prediction.get(str(row["id"]))
'@
$newFeedbackMap = @'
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
$mlText = Replace-Once $ml.Text $oldFeedbackMap.Trim("`r", "`n") $newFeedbackMap.Trim("`r", "`n") 'nurse feedback history response'

# All exact-match checks passed. Create timestamped backups before writing.
$backupDir = Join-Path $env:TEMP ("IntelliTriage_Part2_Integration_Backup_{0}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $backupDir | Out-Null
Copy-Item $doctorRoutingPath (Join-Path $backupDir 'doctor_routing.py')
Copy-Item $mlPredictionPath (Join-Path $backupDir 'ml_demo_prediction.py')

[System.IO.File]::WriteAllText($doctorRoutingPath, $drText.Replace("`n", $dr.Newline), [System.Text.UTF8Encoding]::new($false))
[System.IO.File]::WriteAllText($mlPredictionPath, $mlText.Replace("`n", $ml.Newline), [System.Text.UTF8Encoding]::new($false))

Write-Host 'Backend integration patch applied.' -ForegroundColor Green
Write-Host "Backup directory: $backupDir"
Write-Host 'Changes: speciality+department groups; basic referral visit summary; full nurse prediction feedback history.'
Write-Host 'No SQL migration is required for these API response/grouping changes.'

Push-Location (Join-Path $ProjectRoot 'src\backend')
try {
    python -m py_compile .\routes\doctor_routing.py .\routes\ml_demo_prediction.py
    if ($LASTEXITCODE -ne 0) { throw 'Python syntax validation failed.' }
    python -c "import app; matches=[(r.rule, r.endpoint) for r in app.app.url_map.iter_rules() if r.rule == '/api/doctor/clinical-routes']; print('Clinical mapping POST routes:', matches); assert len(matches) == 1"
    if ($LASTEXITCODE -ne 0) { throw 'Flask import or route registration validation failed.' }
}
finally { Pop-Location }
Write-Host 'Python syntax and Flask route checks passed.' -ForegroundColor Green
