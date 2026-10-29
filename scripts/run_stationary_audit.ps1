param([string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    & $Python -m edge.audit_stationary
    if ($LASTEXITCODE -ne 0) { throw 'Stationary target audit failed; refresh the video report and source metadata.' }
} finally { Pop-Location }
