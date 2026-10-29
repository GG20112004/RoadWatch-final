param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [string]$Source = 'data/source/accident_sample.mp4',
    [double]$Seconds = 10
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
$env:YOLO_CONFIG_DIR = Join-Path (Get-Location) '.ultralytics'
New-Item -ItemType Directory -Force -Path $env:YOLO_CONFIG_DIR | Out-Null
$env:YOLO_AUTOINSTALL = 'false'
& $Python -m edge.demo_accident --source $Source --seconds $Seconds
if ($LASTEXITCODE -ne 0) { throw 'Accident model test failed.' }
