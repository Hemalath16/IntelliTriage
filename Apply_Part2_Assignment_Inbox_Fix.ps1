$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = (Get-Location).Path
$ExpectedBranch = 'part2/fix-nurse-doctor-workflow-20261216'
$SourcePath = Join-Path $ProjectRoot 'src\backend\routes\doctor_routing.py'

if (-not (Test-Path (Join-Path $ProjectRoot 'src\backend\app.py'))) {
    throw 'Run this script from D:\IntelliTriage. No files changed.'
}
if ((git -C $ProjectRoot branch --show-current).Trim() -ne $ExpectedBranch) {
    throw "Switch to $ExpectedBranch first. No files changed."
}
if (-not (Test-Path $SourcePath)) { throw 'doctor_routing.py was not found. No files changed.' }

$Raw = [System.IO.File]::ReadAllText($SourcePath)
$Newline = if ($Raw.Contains("`r`n")) { "`r`n" } else { "`n" }
$Text = $Raw.Replace("`r`n", "`n")

# Confirm that the first backend patch is present before applying this narrow follow-up.
if ($Text -match '@doctor_routing_bp\.post\("/api/doctor/clinical-routes"\)') {
    throw 'The duplicate route removal from the first patch is not present. No files changed.'
}
if (-not $Text.Contains('latest_prediction_rows')) {
    throw 'The first patch marker latest_prediction_rows is missing. No files changed.'
}

# 1. Split recommendation groups by approved speciality AND department.
$GroupPattern = '(?ms)^            # Consolidate by speciality, even when approved mappings use\n            # different department labels for that same speciality\.\n            group_key = speciality\.casefold\(\)\n            group = group_store\.setdefault\(group_key, \{\n                "department": None,\n                "departments": \[\],$'
$GroupReplacement = @'
            # Keep each approved speciality + department pair separate.
            # Assignment creation intentionally rejects groups that span departments.
            group_key = f"{speciality.casefold()}::{department.casefold()}"
            group = group_store.setdefault(group_key, {
                "department": department,
                "departments": [department],
'@
$GroupMatches = [regex]::Matches($Text, $GroupPattern)
if ($GroupMatches.Count -eq 0 -and -not $Text.Contains('group_key = f"{speciality.casefold()}::{department.casefold()}"')) {
    throw 'Could not identify the speciality grouping block. No files changed.'
}
if ($GroupMatches.Count -gt 1) { throw 'More than one speciality grouping block found. No files changed.' }
if ($GroupMatches.Count -eq 1) {
    $Text = [regex]::Replace($Text, $GroupPattern, $GroupReplacement.TrimEnd("`r", "`n"), 1)
}

# 2. Sort separate speciality/department groups deterministically.
$OldSort = 'groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold()))'
$NewSort = 'groups.sort(key=lambda item: (item["routing_priority"] is None, item["routing_priority"] or 999, item["speciality"].casefold(), item["department"].casefold()))'
if ($Text.Contains($OldSort)) { $Text = $Text.Replace($OldSort, $NewSort) }
elseif (-not $Text.Contains($NewSort)) { throw 'Could not identify the recommendation sorting line. No files changed.' }

# 3. Include only basic visit/referral context in the doctor assignment inbox.
# Full clinical detail continues to come from the separately guarded clinical-record API.
$OldInboxPattern = '(?ms)^        for record in records:\n            record\["patient"\] = patient_map\.get\(str\(record\.get\("patient_id"\)\), \{\}\)\n\n        # Dashboard urgency counts come ONLY from saved triage_assessments\.$'
$InboxReplacement = @'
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
            # Expose only basic referral context while status is REQUESTED.
            if str(visit_summary.get("patient_id")) == str(record.get("patient_id")):
                record["visit"] = visit_summary
            else:
                record["visit"] = {}

        # Dashboard urgency counts come ONLY from saved triage_assessments.
'@
$InboxMatches = [regex]::Matches($Text, $OldInboxPattern)
if ($InboxMatches.Count -eq 0 -and -not $Text.Contains('visit_summary = visit_map.get(str(record.get("visit_id")), {})')) {
    throw 'Could not identify the doctor inbox enrichment block. No files changed.'
}
if ($InboxMatches.Count -gt 1) { throw 'More than one doctor inbox enrichment block found. No files changed.' }
if ($InboxMatches.Count -eq 1) {
    $Text = [regex]::Replace($Text, $OldInboxPattern, $InboxReplacement.TrimEnd("`r", "`n"), 1)
}

# Validate all intended behaviours before writing.
if (-not $Text.Contains('group_key = f"{speciality.casefold()}::{department.casefold()}"')) { throw 'Speciality/department grouping validation failed. No files changed.' }
if (-not $Text.Contains($NewSort)) { throw 'Recommendation sorting validation failed. No files changed.' }
if (-not $Text.Contains('visit_summary = visit_map.get(str(record.get("visit_id")), {})')) { throw 'Doctor inbox visit-summary validation failed. No files changed.' }

$BackupDir = Join-Path $env:TEMP ("IntelliTriage_Part2_Inbox_Backup_{0}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
Copy-Item $SourcePath (Join-Path $BackupDir 'doctor_routing.py')
[System.IO.File]::WriteAllText($SourcePath, $Text.Replace("`n", $Newline), [System.Text.UTF8Encoding]::new($false))

Write-Host 'PART 2 ASSIGNMENT INBOX FIX APPLIED.' -ForegroundColor Green
Write-Host 'Updated doctor recommendation grouping by speciality + department.'
Write-Host 'Updated doctor assignment inbox with basic referral information only.'
Write-Host "Backup directory: $BackupDir"

$Python = Join-Path $ProjectRoot 'src\backend\.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw "Backend virtualenv Python missing. Source was written and backed up at $BackupDir." }
Push-Location (Join-Path $ProjectRoot 'src\backend')
try {
    & $Python -m py_compile 'routes\doctor_routing.py'
    if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed. Restore doctor_routing.py from the backup.' }
    & $Python -c "import app; matches=[(r.rule, sorted(r.methods), r.endpoint) for r in app.app.url_map.iter_rules() if r.rule == '/api/doctor/clinical-routes' and 'POST' in r.methods]; print('Clinical mapping POST routes:', matches); assert len(matches) == 1"
    if ($LASTEXITCODE -ne 0) { throw 'Flask route registration check failed. Restore doctor_routing.py from the backup.' }
}
finally { Pop-Location }
Write-Host 'Python syntax and Flask route checks passed.' -ForegroundColor Green
Write-Host 'No database migration is required for this patch.'
