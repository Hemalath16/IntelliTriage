$ErrorActionPreference = "Stop"

$root = (Get-Location).Path
$required = @(
  "src/frontend/src/services/api.js",
  "src/backend/app.py",
  ".github/workflows/nextjs.yml"
)
foreach ($file in $required) {
  if (-not (Test-Path (Join-Path $root $file))) {
    throw "Run this script from the IntelliTriage repository root. Missing: $file"
  }
}

function Backup-And-Write($relativePath, $newContent) {
  $path = Join-Path $root $relativePath
  $backup = "$path.before-frontend-fix.bak"
  if (-not (Test-Path $backup)) {
    Copy-Item $path $backup
  }
  Set-Content -Path $path -Value $newContent -Encoding utf8
  Write-Host "Updated $relativePath"
}

# 1. API client: never silently call the visitor's localhost in production.
$apiPath = Join-Path $root "src/frontend/src/services/api.js"
$api = Get-Content $apiPath -Raw
$oldApi = @'
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";
'@
$newApi = @'
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "http://127.0.0.1:5000" : "");
'@
if ($api.Contains($oldApi)) {
  $api = $api.Replace($oldApi, $newApi)
} elseif (-not $api.Contains('import.meta.env.DEV ? "http://127.0.0.1:5000" : ""')) {
  throw "api.js did not match the expected version. No further files were changed."
}
$oldFetch = @'
  const response = await fetch(
    `${API_BASE_URL}${endpoint}`,
'@
$newFetch = @'
  if (!API_BASE_URL) {
    throw new Error(
      "Frontend API URL is not configured. Set VITE_API_BASE_URL to the deployed IntelliTriage backend URL."
    );
  }

  const response = await fetch(
    `${API_BASE_URL}${endpoint}`,
'@
if ($api.Contains($oldFetch)) {
  $api = $api.Replace($oldFetch, $newFetch)
} elseif (-not $api.Contains("Frontend API URL is not configured.")) {
  throw "Could not locate apiRequest fetch block. No further files were changed."
}
Backup-And-Write "src/frontend/src/services/api.js" $api

# 2. GitHub Pages build: inject the repository Actions variable.
$workflowPath = Join-Path $root ".github/workflows/nextjs.yml"
$workflow = Get-Content $workflowPath -Raw
$oldBuild = @'
      - name: Build React application with Vite
        working-directory: src/frontend
        run: npm run build -- --base=/IntelliTriage/
'@
$newBuild = @'
      - name: Build React application with Vite
        working-directory: src/frontend
        env:
          VITE_API_BASE_URL: ${{ vars.VITE_API_BASE_URL }}
        run: npm run build -- --base=/IntelliTriage/
'@
if ($workflow.Contains($oldBuild)) {
  $workflow = $workflow.Replace($oldBuild, $newBuild)
} elseif (-not $workflow.Contains('VITE_API_BASE_URL: ${{ vars.VITE_API_BASE_URL }}')) {
  throw "Workflow build step did not match the expected version. Check the workflow manually."
}
Backup-And-Write ".github/workflows/nextjs.yml" $workflow

# 3. Flask CORS: add the deployed frontend origin via environment variable.
$appPath = Join-Path $root "src/backend/app.py"
$app = Get-Content $appPath -Raw
if (-not $app.Contains("import os")) {
  $app = $app.Replace("from flask import Flask, jsonify", "import os`nfrom flask import Flask, jsonify")
}
$oldCors = @'
CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            ]
        }
    },
'@
$newCors = @'
_frontend_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]
_frontend_origins.extend([
    "http://localhost:5173",
    "http://127.0.0.1:5173",
])

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": list(dict.fromkeys(_frontend_origins))
        }
    },
'@
if ($app.Contains($oldCors)) {
  $app = $app.Replace($oldCors, $newCors)
} elseif (-not $app.Contains('_frontend_origins = [')) {
  throw "CORS block did not match the expected version. Check app.py manually."
}
Backup-And-Write "src/backend/app.py" $app

Write-Host ""
Write-Host "Frontend configuration patch applied. Backups were saved beside each changed file."
Write-Host "Next: configure the VITE_API_BASE_URL Actions variable and FRONTEND_ORIGINS backend environment variable."
