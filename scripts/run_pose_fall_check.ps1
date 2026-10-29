param([switch]$CachedOnly,[string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR = Join-Path (Get-Location) '.ultralytics'
    $env:YOLO_AUTOINSTALL = 'false'
    if (-not $CachedOnly) {
        & $Python -m edge.check_pose_falls
        if ($LASTEXITCODE -ne 0) { throw 'Existing pose fall rule evaluation failed.' }
    }
    & $Python -m edge.compare_pose_falls
    if ($LASTEXITCODE -ne 0) { throw 'Offline torso fall comparison failed.' }
} finally { Pop-Location }
