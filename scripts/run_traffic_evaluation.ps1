param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $env:YOLO_CONFIG_DIR = Join-Path (Get-Location) '.ultralytics'
    $env:YOLO_AUTOINSTALL = 'false'
    if ($PrepareOnly) {
        & $Python -m edge.evaluate_traffic --prepare-only
    } else {
        & $Python -m edge.evaluate_traffic
    }
    if ($LASTEXITCODE -ne 0) { throw 'Highway/crowd video replay failed; inspect the manifest or saved report.' }
} finally {
    Pop-Location
}
