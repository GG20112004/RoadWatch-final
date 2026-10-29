param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    & $Python -m edge.prepare_video_previews
    if ($LASTEXITCODE -ne 0) { throw 'Video preview preparation failed; original videos were preserved.' }
} finally { Pop-Location }
