param([string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    & node scripts/check_teammate_model.cjs
    if ($LASTEXITCODE -ne 0) { throw 'Shipped teammate TFjs check failed.' }
    & $Python -m edge.check_teammate_adapter
    if ($LASTEXITCODE -ne 0) { throw 'Teammate PyTorch parity check failed.' }
} finally { Pop-Location }
