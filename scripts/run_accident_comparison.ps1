param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    if ($PrepareOnly) { & $Python -m edge.compare_accident --prepare-only }
    else { & $Python -m edge.compare_accident }
    if ($LASTEXITCODE -ne 0) { throw 'Accident comparison failed; live weights remain unchanged.' }
} finally {
    Pop-Location
}
