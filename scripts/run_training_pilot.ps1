param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [string]$VideosRoot = '',
    [switch]$Train,
    [int]$Epochs = 20
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    if ($VideosRoot) {
        & $Python -m edge.prepare_training_data --videos-root $VideosRoot
        if ($LASTEXITCODE -ne 0) { throw 'Source registration failed.' }
    } elseif (-not (Test-Path -LiteralPath 'data/training/manifest.json')) {
        & $Python -m edge.prepare_training_data
        if ($LASTEXITCODE -ne 0) { throw 'Pilot manifest preparation failed.' }
    }
    if ($Train) {
        & $Python -m edge.train_temporal --epochs $Epochs
    } else {
        & $Python -m edge.train_temporal --check
    }
    if ($LASTEXITCODE -eq 2) { Write-Host 'Training is blocked until the listed data issues are resolved.' }
    elseif ($LASTEXITCODE -ne 0) { throw 'Training pilot failed.' }
} finally {
    Pop-Location
}
