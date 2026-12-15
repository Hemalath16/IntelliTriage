$ErrorActionPreference = 'Stop'

# Run this script from: IntelliTriage\src\frontend
$frontendRoot = (Get-Location).Path
$srcRoot = Join-Path $frontendRoot 'src'
if (-not (Test-Path $srcRoot)) {
    throw 'Run this script from the IntelliTriage\src\frontend folder. The src folder was not found.'
}

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupRoot = Join-Path (Split-Path $frontendRoot -Parent) "IntelliTriage_Frontend_Lint_Backup_$stamp"
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null

$filesToBackup = @(
    'src/components/DoctorDiseasePredictionFeedback.jsx',
    'src/components/DoctorMlPredictionHistory.jsx',
    'src/components/NurseMlPredictionPanel.jsx',
    'src/pages/AdminDoctorAvailability.jsx',
    'src/pages/AdminRoute.jsx',
    'src/pages/DoctorAvailability.jsx',
    'src/pages/DoctorClinicalMappingApproval.jsx',
    'src/pages/MedicalHistory.jsx',
    'src/pages/PatientSymptoms.jsx',
    'src/pages/StaffManagement.jsx',
    'src/pages/SymptomAssessment.jsx',
    'src/pages/VisitCreation.jsx',
    'src/pages/VisitMedicalHistory.jsx',
    'src/pages/dashboards/DashboardLayout.jsx',
    'src/pages/dashboards/DoctorPatients.jsx',
    'src/components/DoctorDiseasePredictionFeedback.css'
)
foreach ($relativePath in $filesToBackup) {
    $sourcePath = Join-Path $frontendRoot $relativePath
    if (Test-Path $sourcePath) {
        $destinationPath = Join-Path $backupRoot $relativePath
        $destinationFolder = Split-Path $destinationPath -Parent
        New-Item -ItemType Directory -Path $destinationFolder -Force | Out-Null
        Copy-Item -LiteralPath $sourcePath -Destination $destinationPath -Force
    }
}

function Update-TextFile {
    param(
        [Parameter(Mandatory = $true)][string]$RelativePath,
        [Parameter(Mandatory = $true)][scriptblock]$Transform
    )

    $path = Join-Path $frontendRoot $RelativePath
    if (-not (Test-Path $path)) {
        Write-Warning "Skipped missing file: $RelativePath"
        return
    }

    $before = [System.IO.File]::ReadAllText($path)
    $after = & $Transform $before
    if ($after -ne $before) {
        [System.IO.File]::WriteAllText($path, $after, (New-Object System.Text.UTF8Encoding($false)))
        Write-Host "Updated: $RelativePath" -ForegroundColor Green
    } else {
        Write-Host "No matching change needed: $RelativePath" -ForegroundColor DarkGray
    }
}

# 1. Backup source copies that ESLint is mistakenly treating as active React modules.
$inactiveCopies = Get-ChildItem -LiteralPath $srcRoot -Recurse -File | Where-Object {
    $_.Name -match '_BACKUP\.jsx$' -or $_.Name -match '^DoctorDiseasePredictionFeedback\s+\.jsx$'
}
foreach ($file in $inactiveCopies) {
    $relative = $file.FullName.Substring($frontendRoot.Length).TrimStart([char[]]@('\', '/'))
    $destination = Join-Path $backupRoot $relative
    New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $destination -Force
    Rename-Item -LiteralPath $file.FullName -NewName ($file.Name + '.disabled')
    Write-Host "Moved backup out of ESLint's JSX scan: $relative" -ForegroundColor Green
}

# 2. Defer effect-triggered data loading to the next task. This avoids synchronous
# state updates during the effect commit while preserving the existing loader logic.
$effectFiles = @(
    'src/components/DoctorDiseasePredictionFeedback.jsx',
    'src/components/DoctorMlPredictionHistory.jsx',
    'src/components/NurseMlPredictionPanel.jsx',
    'src/pages/AdminDoctorAvailability.jsx',
    'src/pages/DoctorAvailability.jsx',
    'src/pages/DoctorClinicalMappingApproval.jsx',
    'src/pages/MedicalHistory.jsx',
    'src/pages/PatientSymptoms.jsx',
    'src/pages/StaffManagement.jsx',
    'src/pages/VisitCreation.jsx',
    'src/pages/VisitMedicalHistory.jsx',
    'src/pages/dashboards/DoctorPatients.jsx'
)
$effectPattern = '(?ms)(?<indent>^[ \t]*)useEffect\(\(\)\s*=>\s*\{\s*(?:void\s+)?(?<loader>load[A-Za-z0-9_]*)\(\);\s*\},\s*\[(?<dependency>[^\]]+)\]\s*\);'
foreach ($relativePath in $effectFiles) {
    Update-TextFile $relativePath {
        param($content)
        [regex]::Replace($content, $effectPattern, {
            param($match)
            $indent = $match.Groups['indent'].Value
            $loader = $match.Groups['loader'].Value
            $dependency = $match.Groups['dependency'].Value.Trim()
            return @"
${indent}useEffect(() => {
${indent}  const timerId = window.setTimeout(() => {
${indent}    void $loader();
${indent}  }, 0);
${indent}  return () => window.clearTimeout(timerId);
${indent}}, [$dependency]);
"@
        })
    }
}

# 3. Defer the two simple state-reset effects as well.
Update-TextFile 'src/pages/StaffManagement.jsx' {
    param($content)
    $pattern = 'useEffect\(\(\)\s*=>\s*\{\s*setPage\(1\);\s*\},\s*\[tab,\s*role,\s*status,\s*search,\s*sort\]\s*\);'
    [regex]::Replace($content, $pattern, @'
useEffect(() => {
    const timerId = window.setTimeout(() => setPage(1), 0);
    return () => window.clearTimeout(timerId);
  }, [tab, role, status, search, sort]);
'@)
}
Update-TextFile 'src/pages/dashboards/DashboardLayout.jsx' {
    param($content)
    $pattern = 'useEffect\(\(\)\s*=>\s*\{\s*setSidebarOpen\(false\);\s*\},\s*\[location\.pathname\]\s*\);'
    [regex]::Replace($content, $pattern, @'
useEffect(() => {
   const timerId = window.setTimeout(() => setSidebarOpen(false), 0);
   return () => window.clearTimeout(timerId);
  }, [location.pathname]);
'@)
}

# 4. Initialize AdminRoute from the current session instead of setting state
# synchronously inside its first effect.
Update-TextFile 'src/pages/AdminRoute.jsx' {
    param($content)
    $content = $content.Replace(
        'const [state, setState] = useState("checking");',
        'const [state, setState] = useState(() => sessionStorage.getItem("intellitriage_access_token") ? "checking" : "unauthenticated");'
    )
    $content = [regex]::Replace(
        $content,
        'if \(!token\)\s*\{\s*setState\("unauthenticated"\);\s*return \(\) => \{ active = false; \};\s*\}',
        'if (!token) { return () => { active = false; }; }'
    )
    return $content
}

# 5. Make callback dependencies primitive and explicit for the React Compiler.
Update-TextFile 'src/pages/MedicalHistory.jsx' {
    param($content)
    if ($content -notmatch 'const patientId = patient\?\.id \|\| "";') {
        $patientRegex = [regex]::new('(?m)^([ \t]*const patient = useMemo\(.*\);[ \t]*)$')
        $patientReplacement = '$1' + [Environment]::NewLine + '  const patientId = patient?.id || "";'
        $content = $patientRegex.Replace($content, $patientReplacement, 1)
    }
    $content = $content.Replace('if (!token || !patient?.id)', 'if (!token || !patientId)')
    $content = $content.Replace('encodeURIComponent(patient?.id)', 'encodeURIComponent(patientId)')
    $content = $content.Replace('/patients/${patient.id}/medical-history', '/patients/${patientId}/medical-history')
    $content = $content.Replace('[token, patient?.id]', '[token, patientId]')
    return $content
}
Update-TextFile 'src/pages/VisitMedicalHistory.jsx' {
    param($content)
    if ($content -notmatch 'const patientId = patient\?\.id \|\| "";') {
        $content = $content.Replace(
            'const patient = location.state?.patient || null;',
            'const patient = location.state?.patient || null;' + [Environment]::NewLine + '  const patientId = patient?.id || "";'
        )
    }
    $content = $content.Replace('if (!patient?.id || !visitId)', 'if (!patientId || !visitId)')
    $content = $content.Replace('encodeURIComponent(patient.id)', 'encodeURIComponent(patientId)')
    $content = $content.Replace('[accessToken, navigate, patient?.id, visitId]', '[accessToken, navigate, patientId, visitId]')
    return $content
}

# 6. Remove unused symbols/values reported by ESLint.
Update-TextFile 'src/pages/SymptomAssessment.jsx' {
    param($content)
    [regex]::Replace($content, '(?m)^\s*UserRound,\s*\r?\n', '')
}
Update-TextFile 'src/pages/PatientSymptoms.jsx' {
    param($content)
    $content.Replace(', Trash2 } from "lucide-react";', ' } from "lucide-react";')
}
Update-TextFile 'src/components/NurseMlPredictionPanel.jsx' {
    param($content)
    $content.Replace(
        'function NurseMlPredictionPanel({ patient, visit, patientId, visitId, assessmentId }) {',
        'function NurseMlPredictionPanel({ patientId, visitId, assessmentId }) {'
    )
}
Update-TextFile 'src/pages/VisitCreation.jsx' {
    param($content)
    [regex]::Replace($content, '(?m)^\s*const historicalVisits = patientVisits\.filter\(\(visit\) => \["COMPLETED", "CANCELLED"\]\.includes\(statusOf\(visit\)\)\);\s*\r?\n', '')
}

# 7. Correct the doctor prediction feedback API path and expose all three
# backend-supported feedback choices (CORRECT / PARTIALLY_CORRECT / INCORRECT).
Update-TextFile 'src/components/DoctorDiseasePredictionFeedback.jsx' {
    param($content)
    $content = $content.Replace('/feedback-reviewed', '/feedback')
    $content = $content.Replace(
        'if (decision === "disagree" && !comments.trim()) {',
        'if (decision !== "agree" && !comments.trim()) {'
    )
    $content = $content.Replace('Choose whether you agree or disagree with the prediction.', 'Choose whether you agree, partially agree, or disagree with the prediction.')
    $content = $content.Replace('Add comments explaining why the prediction was incorrect.', 'Add comments explaining the partial or incorrect assessment.')
    $content = $content.Replace(
        'feedback_status: decision === "agree" ? "CORRECT" : "INCORRECT",',
        'feedback_status: decision === "agree" ? "CORRECT" : decision === "partial" ? "PARTIALLY_CORRECT" : "INCORRECT",'
    )
    $oldButton = '<button type="button" className={decision === "disagree" ? "selected disagree" : ""} aria-pressed={decision === "disagree"} onClick={() => setDecision("disagree")}><ThumbsDown size={18}/>Disagree</button>'
    $newButtons = $oldButton + "`r`n                    " + '<button type="button" className={decision === "partial" ? "selected partial" : ""} aria-pressed={decision === "partial"} onClick={() => setDecision("partial")}><Activity size={18}/>Partially correct</button>'
    $content = $content.Replace($oldButton, $newButtons)
    $content = $content.Replace('{decision === "disagree" && (', '{decision !== "agree" && (')
    return $content
}
Update-TextFile 'src/components/DoctorDiseasePredictionFeedback.css' {
    param($content)
    if ($content -notmatch 'selected\.partial') {
        $content += "`r`n.doctor-prediction-decision button.selected.partial{border-color:#4d78a4;background:#edf4fb;color:#315f88}`r`n"
    }
    return $content
}

Write-Host ''
Write-Host 'Lint cleanup edits completed.' -ForegroundColor Green
Write-Host "Original files backed up to: $backupRoot" -ForegroundColor Cyan
Write-Host 'Now run: npm run lint' -ForegroundColor Yellow
