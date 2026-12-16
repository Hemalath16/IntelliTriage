$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ProjectRoot = (Get-Location).Path
$ExpectedCommit = 'badce5961922c8f7e768fabdeb5984259548d462'
$ExpectedBranch = 'part2/fix-nurse-doctor-workflow-20261216'

if (-not (Test-Path (Join-Path $ProjectRoot 'src\backend\app.py'))) {
    throw 'Run this script from the IntelliTriage project root (D:\IntelliTriage).'
}

$head = (git -C $ProjectRoot rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $head -ne $ExpectedCommit) {
    throw "Unexpected Git HEAD. Expected $ExpectedCommit but found '$head'. Stop and inspect the current branch before applying this patch."
}

$branch = (git -C $ProjectRoot branch --show-current).Trim()
if ($branch -ne $ExpectedBranch) {
    throw "Wrong branch '$branch'. Create/switch to '$ExpectedBranch' before applying this patch."
}

& git -C $ProjectRoot diff --quiet
if ($LASTEXITCODE -ne 0) { throw 'Tracked working-tree changes already exist. Commit or safely preserve them before applying this patch.' }
& git -C $ProjectRoot diff --cached --quiet
if ($LASTEXITCODE -ne 0) { throw 'Staged changes already exist. Commit or safely preserve them before applying this patch.' }

function Read-NormalizedFile([string]$Path) {
    $raw = [System.IO.File]::ReadAllText($Path)
    $newline = if ($raw.Contains("`r`n")) { "`r`n" } else { "`n" }
    return [pscustomobject]@{ Text = $raw.Replace("`r`n", "`n"); Newline = $newline }
}

function Replace-ExactOnce([string]$Content, [string]$Old, [string]$New, [string]$Label) {
    $count = ([regex]::Matches($Content, [regex]::Escape($Old))).Count
    if ($count -ne 1) { throw "Expected exactly one source match for '$Label'; found $count. No files have been changed." }
    return $Content.Replace($Old, $New)
}

function Remove-RegexOnce([string]$Content, [string]$Pattern, [string]$Label) {
    $regex = [regex]::new($Pattern, [System.Text.RegularExpressions.RegexOptions]::Multiline -bor [System.Text.RegularExpressions.RegexOptions]::Singleline)
    $matches = $regex.Matches($Content)
    if ($matches.Count -ne 1) { throw "Expected exactly one source block for '$Label'; found $($matches.Count). No files have been changed." }
    return $regex.Replace($Content, '', 1)
}

$doctorRoutingPath = Join-Path $ProjectRoot 'src\backend\routes\doctor_routing.py'
$mlPredictionPath = Join-Path $ProjectRoot 'src\backend\routes\ml_demo_prediction.py'
$clinicalReviewPath = Join-Path $ProjectRoot 'src\backend\routes\doctor_clinical_review.py'
$migrationPath = Join-Path $ProjectRoot 'src\backend\migrations\20261216_doctor_prediction_read_requires_acceptance.sql'

foreach ($path in @($doctorRoutingPath, $mlPredictionPath, $clinicalReviewPath)) {
    if (-not (Test-Path $path)) { throw "Required source file missing: $path" }
}
$migrationAlreadyProvided = Test-Path $migrationPath

$doctorRouting = Read-NormalizedFile $doctorRoutingPath
$mlPrediction = Read-NormalizedFile $mlPredictionPath
$clinicalReview = Read-NormalizedFile $clinicalReviewPath

# 1. Keep the dedicated clinical_mapping_approval blueprint as the only
# implementation of POST /api/doctor/clinical-routes.
$doctorRoutingText = Remove-RegexOnce $doctorRouting.Text '(?ms)^@doctor_routing_bp\.post\("/api/doctor/clinical-routes"\)\n.*?(?=^@doctor_routing_bp\.post\("/api/doctor/clinical-route-priorities"\))' 'duplicate clinical route approval endpoint'

# 2. A doctor can retrieve a prediction only after accepting the assignment.
$mlPredictionText = Replace-ExactOnce $mlPrediction.Text 'if assignment.get("assignment_status") not in {"REQUESTED", "ACCEPTED", "COMPLETED"}:' 'if assignment.get("assignment_status") not in {"ACCEPTED", "COMPLETED"}:' 'prediction read requires accepted assignment'
$mlPredictionText = Replace-ExactOnce $mlPredictionText '"error": "Assignment is not available for clinical review"' '"error": "Accept the assignment before viewing its prediction"' 'prediction access error message'

# 3. Align the active feedback endpoint with the database trigger:
# every feedback requires a confirmed diagnosis; partial/incorrect needs notes.
$oldFeedbackValidation = @'
    if confirmed_diagnosis is not None and not isinstance(confirmed_diagnosis, str):
        return jsonify({"error": "confirmed_diagnosis must be text"}), 400
    if feedback_notes is not None and not isinstance(feedback_notes, str):
        return jsonify({"error": "feedback_notes must be text"}), 400
    if feedback_status in {"PARTIALLY_CORRECT", "INCORRECT"} and not str(confirmed_diagnosis or "").strip():
        return jsonify({"error": "Enter the clinician-confirmed diagnosis for partial or incorrect feedback"}), 400
'@
$newFeedbackValidation = @'
    if not isinstance(confirmed_diagnosis, str) or not confirmed_diagnosis.strip():
        return jsonify({"error": "A clinician-confirmed diagnosis is required for every feedback record"}), 400
    confirmed_diagnosis = confirmed_diagnosis.strip()
    if len(confirmed_diagnosis) > 250:
        return jsonify({"error": "Confirmed diagnosis must not exceed 250 characters"}), 400
    if feedback_notes is not None and not isinstance(feedback_notes, str):
        return jsonify({"error": "feedback_notes must be text"}), 400
    feedback_notes = feedback_notes.strip() if feedback_notes else None
    if feedback_status in {"PARTIALLY_CORRECT", "INCORRECT"} and not feedback_notes:
        return jsonify({"error": "Correction comments are required for partial or incorrect feedback"}), 400
    if feedback_notes and len(feedback_notes) > 2000:
        return jsonify({"error": "Feedback comments must not exceed 2000 characters"}), 400
'@
$oldFeedbackValidation = $oldFeedbackValidation.Trim("`r", "`n")
$newFeedbackValidation = $newFeedbackValidation.Trim("`r", "`n")
$mlPredictionText = Replace-ExactOnce $mlPredictionText $oldFeedbackValidation $newFeedbackValidation 'prediction feedback validation block'

# 4. Only accepted/completed assignments appear in the doctor's prediction list.
$mlPredictionText = Replace-ExactOnce $mlPredictionText '.in_("assignment_status", ["REQUESTED", "ACCEPTED", "COMPLETED"])' '.in_("assignment_status", ["ACCEPTED", "COMPLETED"])' 'doctor prediction dashboard assignment filter'

# 5. Do not let the nurse create a mapping assignment from arbitrary labels.
# The requested labels must exist in the latest saved research prediction for this visit.
$assignmentAnchor = @'
    try:
        mapping_result = (
            client.table("clinical_specialty_routes")
'@
$assignmentReplacement = @'
    try:
        latest_prediction_rows = (
            client.table("disease_prediction_demo_results")
            .select("id, prediction_output")
            .eq("patient_id", patient_id)
            .eq("visit_id", visit_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
            .data
            or []
        )
        if not latest_prediction_rows:
            return jsonify({
                "error": "Generate and save a research prediction for this patient visit before requesting doctor assignment."
            }), 409

        latest_output = latest_prediction_rows[0].get("prediction_output")
        if not isinstance(latest_output, list):
            return jsonify({"error": "The saved prediction output is invalid. Generate the prediction again."}), 409

        saved_candidate_keys = {
            _normalize_presentation_key(item.get("condition"))
            for item in latest_output
            if isinstance(item, dict) and item.get("condition")
        }
        saved_candidate_keys.discard(None)
        unverified_keys = [key for key in presentation_keys if key not in saved_candidate_keys]
        if unverified_keys:
            return jsonify({
                "error": "Assignment candidates must come from the latest saved prediction for this patient visit.",
                "unverified_presentation_keys": unverified_keys,
            }), 409

        mapping_result = (
            client.table("clinical_specialty_routes")
'@
$assignmentAnchor = $assignmentAnchor.Trim("`r", "`n")
$assignmentReplacement = $assignmentReplacement.Trim("`r", "`n")
$doctorRoutingText = Replace-ExactOnce $doctorRoutingText $assignmentAnchor $assignmentReplacement 'prediction-bound nurse assignment validation'

# 6. Pending requests do not grant access to the patient's clinical record.
# Completed records remain available to the assigned doctor as history.
$oldClinicalStatus = @'
        if assignment.get("assignment_status") not in {
            "REQUESTED",
            "ACCEPTED"
        }:
'@
$newClinicalStatus = @'
        if assignment.get("assignment_status") not in {
            "ACCEPTED",
            "COMPLETED"
        }:
'@
$oldClinicalStatus = $oldClinicalStatus.Trim("`r", "`n")
$newClinicalStatus = $newClinicalStatus.Trim("`r", "`n")
$clinicalReviewText = Replace-ExactOnce $clinicalReview.Text $oldClinicalStatus $newClinicalStatus 'clinical record acceptance gate'
$clinicalReviewText = Replace-ExactOnce $clinicalReviewText '"error": "This assignment is no longer available for clinical review"' '"error": "Accept the assignment before accessing this clinical record"' 'clinical record access error message'

# 7. Keep pending requests in /api/doctor/assignments/me (the assignment inbox),
# but do not return their prediction content in the prediction dashboard.

$sql = @'
-- IntelliTriage Part 2: require doctor acceptance before reading a research prediction.
-- Query name: 20261216_DOCTOR_PREDICTION_READ_REQUIRES_ACCEPTANCE
-- Type: MUTATION. Apply only after 20261212_harden_disease_prediction_demo_access.sql.

DO $$
BEGIN
    IF to_regclass('public.doctor_assignments') IS NULL THEN
        RAISE EXCEPTION 'Required table public.doctor_assignments does not exist.';
    END IF;
    IF to_regclass('public.disease_prediction_demo_results') IS NULL THEN
        RAISE EXCEPTION 'Required table public.disease_prediction_demo_results does not exist.';
    END IF;
    IF to_regprocedure('public.can_doctor_access_prediction_visit(uuid,uuid,uuid,boolean)') IS NULL THEN
        RAISE EXCEPTION 'Required helper public.can_doctor_access_prediction_visit(uuid,uuid,uuid,boolean) is missing. Apply the existing prediction access migration first.';
    END IF;
END
$$;

-- Keep the existing function signature because the already-installed RLS policy
-- calls it with four arguments. Both prediction reads and feedback actions now
-- require an ACCEPTED or COMPLETED assignment.
CREATE OR REPLACE FUNCTION public.can_doctor_access_prediction_visit(
    p_doctor_user_id uuid,
    p_patient_id uuid,
    p_visit_id uuid,
    p_feedback_action boolean DEFAULT false
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.doctor_assignments da
        WHERE da.doctor_user_id = p_doctor_user_id
          AND da.patient_id = p_patient_id
          AND da.visit_id = p_visit_id
          AND da.assignment_status IN ('ACCEPTED', 'COMPLETED')
    );
$$;

REVOKE ALL ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) FROM anon;
GRANT EXECUTE ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) TO authenticated;

COMMENT ON FUNCTION public.can_doctor_access_prediction_visit(uuid, uuid, uuid, boolean) IS
    'RLS helper: a doctor can read an assigned research prediction only after accepting the assignment; ACCEPTED and COMPLETED assignments are permitted.';
'@

# Validate the bundled migration if it was extracted alongside this installer.
if ($migrationAlreadyProvided) {
    $existingSql = [System.IO.File]::ReadAllText($migrationPath).Replace("`r`n", "`n").Trim()
    if ($existingSql -ne $sql.Trim()) { throw "A different migration already exists at $migrationPath. No project files have been changed." }
}

# Validate all replacements before writing anything.
if ($doctorRoutingText -notmatch 'def approve_clinical_route_priority\(') { throw 'Clinical priority handler missing after duplicate-route removal.' }
if ($doctorRoutingText -match 'doctor_routing_bp\.post\("/api/doctor/clinical-routes"\)') { throw 'Duplicate route handler remains in doctor_routing.py.' }
if ($mlPredictionText -notmatch 'confirmed diagnosis is required for every feedback record') { throw 'Feedback validation replacement was not applied.' }
if ($mlPredictionText -notmatch '\["ACCEPTED", "COMPLETED"\]') { throw 'Doctor prediction dashboard status filter was not applied.' }
if ($clinicalReviewText -notmatch '"COMPLETED"') { throw 'Completed clinical-record access was not enabled.' }

$backupRoot = Join-Path $env:TEMP ("IntelliTriage_Part2_Backup_" + (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
Copy-Item $doctorRoutingPath (Join-Path $backupRoot 'doctor_routing.py')
Copy-Item $mlPredictionPath (Join-Path $backupRoot 'ml_demo_prediction.py')
Copy-Item $clinicalReviewPath (Join-Path $backupRoot 'doctor_clinical_review.py')

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($doctorRoutingPath, $doctorRoutingText.Replace("`n", $doctorRouting.Newline), $utf8NoBom)
[System.IO.File]::WriteAllText($mlPredictionPath, $mlPredictionText.Replace("`n", $mlPrediction.Newline), $utf8NoBom)
[System.IO.File]::WriteAllText($clinicalReviewPath, $clinicalReviewText.Replace("`n", $clinicalReview.Newline), $utf8NoBom)
if (-not $migrationAlreadyProvided) {
    [System.IO.File]::WriteAllText($migrationPath, $sql.Replace("`n", "`r`n"), $utf8NoBom)
}

$python = Join-Path $ProjectRoot 'src\backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Backend virtual environment Python was not found: $python. Source files have been updated and backups are in $backupRoot." }

Push-Location (Join-Path $ProjectRoot 'src\backend')
try {
    & $python -m py_compile 'routes\doctor_routing.py' 'routes\ml_demo_prediction.py' 'routes\doctor_clinical_review.py'
    if ($LASTEXITCODE -ne 0) { throw 'Python syntax validation failed. Restore from the backups before proceeding.' }

    & $python -c "import app; matches=[(r.rule, sorted(r.methods), r.endpoint) for r in app.app.url_map.iter_rules() if r.rule == '/api/doctor/clinical-routes' and 'POST' in r.methods]; print('Clinical mapping POST routes:', matches); assert len(matches) == 1, f'Expected one POST route, found {len(matches)}'"
    if ($LASTEXITCODE -ne 0) { throw 'Flask route registration validation failed. Restore from the backups before proceeding.' }

    & $python -c "import joblib, pandas, sklearn, numpy, scipy; print('ML dependencies:', 'joblib='+joblib.__version__, 'pandas='+pandas.__version__, 'scikit-learn='+sklearn.__version__, 'numpy='+numpy.__version__, 'scipy='+scipy.__version__)"
    if ($LASTEXITCODE -ne 0) { Write-Warning 'One or more ML packages could not be imported. Check requirements before running prediction tests.' }
}
finally {
    Pop-Location
}

Write-Host ''
Write-Host 'PART 2 PATCH APPLIED.' -ForegroundColor Green
Write-Host "Backup directory: $backupRoot"
Write-Host "New migration (NOT executed): $migrationPath"
Write-Host 'Next: inspect git diff, run the migration-state check, then apply the SQL migration in Supabase only if its prerequisite migration is already applied.'
