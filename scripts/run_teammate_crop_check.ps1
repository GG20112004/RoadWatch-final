param([string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR = Join-Path (Get-Location) '.ultralytics'
    $env:YOLO_AUTOINSTALL = 'false'
    & $Python -m edge.compare_teammate_crops
    if ($LASTEXITCODE -ne 0) { throw 'Offline teammate person-crop comparison failed.' }
    & $Python -m edge.check_teammate_real_pose_parity
    if ($LASTEXITCODE -ne 0) { throw 'Original-model agreement check on real cached poses failed.' }
} finally { Pop-Location }
