param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    if (-not (Test-Path -LiteralPath 'data/evaluation/manifest.json')) {
        & $Python -m edge.prepare_evaluation
        if ($LASTEXITCODE -ne 0) { throw 'Evaluation data preparation failed.' }
    }
    if (-not $PrepareOnly) {
        & $Python -m edge.evaluate_videos
        if ($LASTEXITCODE -ne 0) { throw 'Evaluation failed. Check the clip manifest and model assets.' }
    }
} finally {
    Pop-Location
}
