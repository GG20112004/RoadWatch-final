param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    if (-not (Test-Path -LiteralPath 'data/evaluation/manifest.json')) {
        & $Python -m edge.prepare_evaluation
        if ($LASTEXITCODE -ne 0) { throw 'Starter preparation failed.' }
    }
    & $Python -m edge.prepare_review_videos
    if ($LASTEXITCODE -ne 0) { throw 'Review video preparation failed.' }
} finally {
    Pop-Location
}
