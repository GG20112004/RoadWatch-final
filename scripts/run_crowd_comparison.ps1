param([string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    & $Python -m edge.check_crowd_motion
    if ($LASTEXITCODE -ne 0) { throw 'Saved-track crowd comparison failed; refresh the video report first.' }
    & $Python -m edge.compare_crowd_motion_burst
    if ($LASTEXITCODE -ne 0) { throw 'Offline motion-burst comparison failed.' }
} finally { Pop-Location }
