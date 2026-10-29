param([switch]$PrepareOnly,[switch]$SkipPreparation,[string]$Python='C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR=Join-Path (Get-Location) '.ultralytics'
    $env:YOLO_AUTOINSTALL='false'
    if (-not $SkipPreparation) {
        & $Python -m edge.prepare_floor_controls
        if ($LASTEXITCODE -ne 0) { throw 'Normal floor-control preparation failed.' }
    }
    if (-not $PrepareOnly) {
        & $Python -m edge.check_floor_controls
        if ($LASTEXITCODE -ne 0) { throw 'Normal floor-control check failed.' }
    }
} finally { Pop-Location }
