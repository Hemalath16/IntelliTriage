$ErrorActionPreference = "Stop"
$backend = Split-Path -Parent $PSScriptRoot
Set-Location $backend

$exporter = Join-Path $PSScriptRoot "export_doctor_feedback_training_data_v2.py"
$trainer = Join-Path $PSScriptRoot "train_doctor_feedback_candidate.py"

Write-Host "[1/2] Exporting exact-snapshot doctor feedback..."
python $exporter
if ($LASTEXITCODE -ne 0) { throw "Feedback export failed. No candidate training was attempted." }

$latest = Get-ChildItem (Join-Path $PSScriptRoot "models\feedback_snapshot_exports") -Filter "doctor_feedback_snapshot_export_v2_*.csv" -File |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $latest) { throw "No feedback export CSV was created." }

Write-Host "[2/2] Checking whether enough reviewed feedback exists for a separate candidate..."
python $trainer --export $latest.FullName
if ($LASTEXITCODE -ne 0) { throw "Feedback candidate pipeline failed. The live model remains unchanged." }

Write-Host "Feedback-learning workflow finished. Review the JSON report before describing the result."
