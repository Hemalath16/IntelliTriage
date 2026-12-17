$ErrorActionPreference = "Stop"
$backend = Split-Path -Parent $PSScriptRoot
Set-Location $backend

Write-Host "[1/3] Auditing Phase 2 review status..."
python .\ml\audit_multimodal_v2_readiness.py
if ($LASTEXITCODE -ne 0) { throw "Phase 2 readiness audit failed." }

Write-Host "[2/3] Finalizing the reviewed Phase 2 dataset..."
python .\ml\complete_multimodal_v2_phase2.py --finalize
if ($LASTEXITCODE -ne 0) {
    throw "Phase 2 is still blocked by unresolved/invalid review entries. Do not auto-approve clinical records. Review the five phase2_review CSV files and rerun this script."
}

Write-Host "[3/3] Training the separate full V2 research candidate..."
python .\ml\train_multimodal_v2.py --dataset .\ml\data\multimodal_v2\multimodal_v2_training.csv --label-source coded_discharge_proxy --folds 5
if ($LASTEXITCODE -ne 0) { throw "Full V2 candidate training failed or lacks sufficient patient-group/class support." }

Write-Host "Phase 2 structural finalization and Phase 3 research candidate training completed. Production model unchanged."
