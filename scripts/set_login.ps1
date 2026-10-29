param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [switch]$Mfa
)
# Add or update a RoadWatch dashboard user (username, hidden password, role admin/operator/auditor/viewer).
# Writes storage/auth.json with salted PBKDF2 hashes and an optional plaintext TOTP secret. Passwords and codes are never logged.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $SetupArgs = @('-m', 'dashboard.set_login')
    if ($Mfa) { $SetupArgs += '--mfa' }
    & $Python @SetupArgs
    if ($LASTEXITCODE -ne 0) { throw 'No user was saved.' }
} finally { Pop-Location }
