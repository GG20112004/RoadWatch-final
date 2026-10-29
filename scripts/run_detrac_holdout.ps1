param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [switch]$SkipDownload,
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR = Join-Path (Get-Location) '.ultralytics'
    $env:YOLO_AUTOINSTALL = 'false'
    if (-not $SkipDownload) {
        & $Python -m edge.prepare_detrac_holdout
        if ($LASTEXITCODE -ne 0) { throw 'Frozen held-out sample preparation failed.' }
    }
    if (-not $PrepareOnly) {
        & $Python -m edge.evaluate_detrac_holdout
        if ($LASTEXITCODE -ne 0) { throw 'Frozen held-out vehicle/tracking measurement failed.' }
    }
} finally { Pop-Location }
