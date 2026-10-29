param(
    [string]$Python = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe',
    [string]$Source = 'third_party/fight-detection/ViolenceDetector/demo.mp4',
    [double]$Seconds = 10,
    [double]$Start = 0
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
& $Python -m edge.demo_fight --source $Source --seconds $Seconds --start $Start
if ($LASTEXITCODE -ne 0) { throw 'Fight inference smoke test failed.' }
