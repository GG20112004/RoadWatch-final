param([string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    & $Python -m edge.setup_teammate_runtime
    if ($LASTEXITCODE -ne 0) { throw 'Teammate model setup failed.' }
} finally { Pop-Location }
