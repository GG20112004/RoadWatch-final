# SCFD fight training pilot (Claude, 19 Oct 2026). Train/validation only.
# Builds the verified manifest, runs the readiness check, then trains a NEW
# offline ResNet18+LSTM candidate. Does not touch live models or thresholds.
$ErrorActionPreference = 'Stop'
$roadRoot = 'C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance'
Set-Location -LiteralPath $roadRoot
$roadPython = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
$env:PYTHONPATH = $roadRoot
$env:YOLO_CONFIG_DIR = Join-Path $roadRoot '.ultralytics'
$env:YOLO_AUTOINSTALL = 'false'
$env:TEMP = Join-Path $roadRoot 'storage\detrac\tmp'
$env:TMP = $env:TEMP
# Python writes warnings/progress to stderr; with 'Stop' PowerShell 5 treats that
# as fatal (NativeCommandError). Exit codes are checked explicitly instead.
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $roadRoot 'storage\training') | Out-Null
$log = Join-Path $roadRoot 'storage\training\scfd-pilot-run.log'

"=== build manifest $(Get-Date -Format o)" | Tee-Object -FilePath $log
& $roadPython 'work\scfd_pilot\build_scfd_manifest.py' 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { "BUILD FAILED" | Tee-Object -FilePath $log -Append; exit 1 }

"=== readiness check" | Tee-Object -FilePath $log -Append
& $roadPython -m edge.train_temporal --manifest 'data/training/scfd-fight-pilot.json' --check 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { "CHECK FAILED - not training" | Tee-Object -FilePath $log -Append; exit 2 }

"=== training $(Get-Date -Format o)" | Tee-Object -FilePath $log -Append
& $roadPython -m edge.train_temporal --manifest 'data/training/scfd-fight-pilot.json' --epochs 20 --frames 16 --seed 154 2>&1 | Tee-Object -FilePath $log -Append
"=== finished exit $LASTEXITCODE $(Get-Date -Format o)" | Tee-Object -FilePath $log -Append
