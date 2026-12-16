$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$sourceRoute = Join-Path $root 'demo_routing.py'
$sourceMigration = Join-Path $root '20261216_academic_demo_routing.sql'
$backend = Join-Path $root 'src\backend'
$targetRoute = Join-Path $backend 'routes\demo_routing.py'
$targetMigration = Join-Path $backend 'migrations\20261216_academic_demo_routing.sql'
$appPath = Join-Path $backend 'app.py'

foreach ($path in @($sourceRoute, $sourceMigration, $appPath)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required package/project file not found: $path. Extract the complete ZIP into D:\IntelliTriage first."
    }
}
if (Test-Path -LiteralPath $targetRoute) { throw "Target already exists; refusing to overwrite: $targetRoute" }
if (Test-Path -LiteralPath $targetMigration) { throw "Migration already exists; refusing to overwrite: $targetMigration" }

$appText = [System.IO.File]::ReadAllText($appPath)
$importMarker = 'from routes.health import health_bp'
$registerMarker = 'app.register_blueprint(health_bp)'
$importCount = ([regex]::Matches($appText, [regex]::Escape($importMarker))).Count
$registerCount = ([regex]::Matches($appText, [regex]::Escape($registerMarker))).Count
if ($importCount -ne 1 -or $registerCount -ne 1) {
    throw "Expected one stable import and registration anchor in app.py; found import=$importCount registration=$registerCount. No files were written."
}
if ($appText.Contains('from routes.demo_routing import demo_routing_bp') -or $appText.Contains('app.register_blueprint(demo_routing_bp)')) {
    throw 'Demo routing is already registered in app.py. No files were written.'
}

$backupDir = Join-Path $env:TEMP ("IntelliTriage_DemoRouting_Backup_" + (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
Copy-Item -LiteralPath $appPath -Destination (Join-Path $backupDir 'app.py')

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$didWriteRoute = $false
$didWriteMigration = $false
try {
    Copy-Item -LiteralPath $sourceRoute -Destination $targetRoute
    $didWriteRoute = $true
    Copy-Item -LiteralPath $sourceMigration -Destination $targetMigration
    $didWriteMigration = $true

    $appText = $appText.Replace($importMarker, $importMarker + "`r`nfrom routes.demo_routing import demo_routing_bp")
    $appText = $appText.Replace($registerMarker, $registerMarker + "`r`napp.register_blueprint(demo_routing_bp)")
    [System.IO.File]::WriteAllText($appPath, $appText, $utf8NoBom)

    Push-Location $backend
    try {
        python -m py_compile .\app.py .\routes\demo_routing.py
        if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed.' }
        python -c "import app; required={'/api/doctor/demo-routing/mappings','/api/nurse/demo-routing/recommendations/batch','/api/nurse/demo-routing/assignments'}; actual={r.rule for r in app.app.url_map.iter_rules()}; missing=sorted(required-actual); print('Academic demo routes:', sorted(required & actual)); print('Missing routes:', missing); raise SystemExit(1 if missing else 0)"
        if ($LASTEXITCODE -ne 0) { throw 'Flask app import or demo route registration check failed.' }
    }
    finally { Pop-Location }

    Write-Host ''
    Write-Host 'ACADEMIC DEMO ROUTING INSTALLED SUCCESSFULLY.' -ForegroundColor Green
    Write-Host "New route: $targetRoute"
    Write-Host "New migration (NOT executed): $targetMigration"
    Write-Host "Backup: $backupDir"
    Write-Host 'Next: apply the SQL migration in Supabase, then create demo mappings from the test doctor accounts.' -ForegroundColor Cyan
}
catch {
    [System.IO.File]::Copy((Join-Path $backupDir 'app.py'), $appPath, $true)
    if ($didWriteRoute -and (Test-Path $targetRoute)) { Remove-Item -LiteralPath $targetRoute -Force }
    if ($didWriteMigration -and (Test-Path $targetMigration)) { Remove-Item -LiteralPath $targetMigration -Force }
    throw "Installation failed and changes were rolled back. Details: $($_.Exception.Message)"
}
