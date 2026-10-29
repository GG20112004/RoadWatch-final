param([switch]$PrepareOnly,[switch]$SkipPreparation,[string]$Python='C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR=Join-Path (Get-Location) '.ultralytics'
    $env:YOLO_AUTOINSTALL='false'
    if (-not $SkipPreparation) {
        & $Python -m edge.prepare_additional_falls
        if ($LASTEXITCODE -ne 0) { throw 'Additional fall source preparation failed.' }
    }
    if (-not $PrepareOnly) {
        & $Python -m edge.check_additional_falls
        if ($LASTEXITCODE -ne 0) { throw 'Frozen additional fall check failed.' }
    }
} finally { Pop-Location }
