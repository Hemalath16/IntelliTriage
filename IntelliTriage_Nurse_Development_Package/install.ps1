$ErrorActionPreference = "Stop"

if (-not (Test-Path ".\src\backend\app.py") -or -not (Test-Path ".\src\frontend\src\App.jsx")) {
    throw "Open PowerShell at the IntelliTriage repository root. Expected src\backend\app.py and src\frontend\src\App.jsx."
}

python .\install.py
if ($LASTEXITCODE -ne 0) {
    throw "The IntelliTriage Nurse Workflow installer failed. Read the error above."
}

Write-Host "Installer completed. Next apply the Supabase migration listed in README_NURSE_UPGRADE.md."
