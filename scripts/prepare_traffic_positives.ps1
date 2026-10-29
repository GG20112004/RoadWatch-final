param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    & $Python -m edge.prepare_traffic_positives
    if ($LASTEXITCODE -ne 0) { throw 'Traffic positive preparation failed; check the download or cached receipt.' }
} finally {
    Pop-Location
}
