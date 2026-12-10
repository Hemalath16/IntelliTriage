$ErrorActionPreference = "Stop"

$Backend = Join-Path (Get-Location) "src\backend"
$Frontend = Join-Path (Get-Location) "src\frontend"

if (-not (Test-Path (Join-Path $Backend ".venv\Scripts\Activate.ps1"))) {
    throw "Backend virtual environment not found at src\backend\.venv. Activate/create it first."
}

Push-Location $Backend
try {
    . .\.venv\Scripts\Activate.ps1
    python -m pip install tzdata
    python -m compileall -q .
    python -m unittest discover -s tests -p "test_doctor_availability_service.py" -v
} finally {
    Pop-Location
}

Push-Location $Frontend
try {
    npm run build
} finally {
    Pop-Location
}

Write-Host "Static verification completed. This does not replace authenticated tests against your Supabase project."
