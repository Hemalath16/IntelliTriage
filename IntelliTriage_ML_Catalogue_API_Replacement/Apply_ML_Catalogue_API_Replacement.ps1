$ErrorActionPreference = 'Stop'

$ProjectRoot = 'D:\IntelliTriage'
$PayloadRoot = Join-Path $PSScriptRoot 'payload'
$SourceApp = Join-Path $PayloadRoot 'src\backend\app.py'
$SourceRoute = Join-Path $PayloadRoot 'src\backend\routes\ml_disease_catalogue.py'
$BackendRoot = Join-Path $ProjectRoot 'src\backend'
$DestinationApp = Join-Path $BackendRoot 'app.py'
$DestinationRoutes = Join-Path $BackendRoot 'routes'
$DestinationRoute = Join-Path $DestinationRoutes 'ml_disease_catalogue.py'

Write-Host 'IntelliTriage ML Catalogue API - full replacement installer' -ForegroundColor Cyan

if (-not (Test-Path $ProjectRoot)) {
    throw "Project folder not found: $ProjectRoot"
}
if (-not (Test-Path $SourceApp) -or -not (Test-Path $SourceRoute)) {
    throw 'Package files are missing. Extract the complete ZIP before running this installer.'
}
if (-not (Test-Path $DestinationApp)) {
    throw "Existing backend app.py not found: $DestinationApp"
}
if (-not (Test-Path $DestinationRoutes)) {
    throw "Backend routes folder not found: $DestinationRoutes"
}

# Confirm this is the expected IntelliTriage app.py structure before replacement.
$existingApp = Get-Content -LiteralPath $DestinationApp -Raw
$requiredMarkers = @(
    'from routes.admin import admin_bp',
    'app.register_blueprint(admin_bp)',
    'from routes.demo_routing import demo_routing_bp',
    'app.register_blueprint(demo_routing_bp)'
)
foreach ($marker in $requiredMarkers) {
    if (-not $existingApp.Contains($marker)) {
        throw "The current app.py does not match the supplied version. Missing marker: $marker. No files were changed."
    }
}

$backupFolder = Join-Path $ProjectRoot ("backups\ml_catalogue_api_" + (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $backupFolder -Force | Out-Null
Copy-Item -LiteralPath $DestinationApp -Destination (Join-Path $backupFolder 'app.py') -Force
if (Test-Path $DestinationRoute) {
    Copy-Item -LiteralPath $DestinationRoute -Destination (Join-Path $backupFolder 'ml_disease_catalogue.py') -Force
}

Copy-Item -LiteralPath $SourceRoute -Destination $DestinationRoute -Force
Copy-Item -LiteralPath $SourceApp -Destination $DestinationApp -Force

# Verify exact blueprint import and registration are present exactly once.
$installedApp = Get-Content -LiteralPath $DestinationApp -Raw
$importCount = ([regex]::Matches($installedApp, '(?m)^from routes\.ml_disease_catalogue import ml_disease_catalogue_bp\s*$')).Count
$registrationCount = ([regex]::Matches($installedApp, '(?m)^app\.register_blueprint\(ml_disease_catalogue_bp\)\s*$')).Count
if ($importCount -ne 1 -or $registrationCount -ne 1) {
    throw "Blueprint import/registration verification failed. Import count=$importCount; registration count=$registrationCount. Backup: $backupFolder"
}

# Syntax-check both complete Python files using the project's virtual environment.
$PythonExe = Join-Path $BackendRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $PythonExe)) {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonCommand) {
        throw "Files installed, but Python was not found for syntax verification. Backup: $backupFolder"
    }
    $PythonExe = $PythonCommand.Source
}

Push-Location $BackendRoot
try {
    & $PythonExe -m py_compile '.\app.py' '.\routes\ml_disease_catalogue.py'
    if ($LASTEXITCODE -ne 0) {
        throw "Python syntax check failed. Restore files from: $backupFolder"
    }
}
finally {
    Pop-Location
}

Write-Host ''
Write-Host 'SUCCESS: Both complete files were installed.' -ForegroundColor Green
Write-Host "Backend route: $DestinationRoute"
Write-Host "Complete app:  $DestinationApp"
Write-Host "Backup:        $backupFolder"
Write-Host 'Python syntax check: PASSED'
Write-Host ''
Write-Host 'Next: restart Flask. No Supabase SQL is required for this API installation.' -ForegroundColor Yellow
