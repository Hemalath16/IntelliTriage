$ErrorActionPreference = 'Stop'

$backend = 'C:\Users\hemal\IntelliTriage\src\backend'
Set-Location $backend

$requiredFiles = @(
    '.\ml\build_multimodal_v2_pilot.py',
    '.\ml\train_multimodal_v2_pilot.py',
    '.\ml\requirements-phase3.txt',
    '.\ml\data\multimodal_v2\import_staging\mimic_iv_ed_v2_encounter_features_staging.csv',
    '.\ml\data\multimodal_v2\import_staging\mimic_iv_ed_v2_diagnosis_labels_staging.csv',
    '.\ml\data\multimodal_v2\import_staging\mimic_iv_ed_v2_import_audit.json'
)

foreach ($file in $requiredFiles) {
    if (-not (Test-Path -LiteralPath $file)) {
        throw "Required file missing: $file"
    }
}

Write-Host 'STEP 1/4: Installing Phase 3 dependencies...' -ForegroundColor Cyan
python -m pip install -r .\ml\requirements-phase3.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }

Write-Host 'STEP 2/4: Compiling both pilot scripts...' -ForegroundColor Cyan
python -m py_compile .\ml\build_multimodal_v2_pilot.py
if ($LASTEXITCODE -ne 0) { throw 'Phase 2 pilot script compilation failed.' }
python -m py_compile .\ml\train_multimodal_v2_pilot.py
if ($LASTEXITCODE -ne 0) { throw 'Phase 3 pilot script compilation failed.' }

Write-Host 'STEP 3/4: Building the limited-scope Phase 2 dataset...' -ForegroundColor Cyan
python .\ml\build_multimodal_v2_pilot.py
if ($LASTEXITCODE -ne 0) { throw 'Phase 2 pilot dataset build failed. Read the error above.' }

Write-Host 'STEP 4/4: Running Phase 3 three-fold patient-grouped pilot training...' -ForegroundColor Cyan
python .\ml\train_multimodal_v2_pilot.py --folds 3 --min-patients-per-class 3
if ($LASTEXITCODE -ne 0) { throw 'Phase 3 pilot training failed or is infeasible. Read the error and feasibility report above.' }

Write-Host ''
Write-Host 'PILOT PIPELINE FINISHED.' -ForegroundColor Green
Write-Host 'Dataset: ml\data\multimodal_v2\pilot\mimic_iv_ed_v2_coded_proxy_pilot.csv'
Write-Host 'Reports: ml\reports\multimodal_v2_pilot\'
Write-Host 'Artifact: ml\models\multimodal_v2_pilot\intellitriage_multimodal_v2_pilot.joblib'
Write-Host 'This is a limited-scope research pilot, not clinical validation or production approval.' -ForegroundColor Yellow
