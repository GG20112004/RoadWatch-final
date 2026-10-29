# SCFD fight pilot with Kinetics-pretrained R(2+1)D-18 (Claude, 19 Oct 2026).
# Uses the already-built, verified manifest data/training/scfd-fight-pilot.json.
# Train/validation only. New run folder under artifacts/models/training/video_runs/.
$ErrorActionPreference = 'Stop'
$roadRoot = 'C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance'
Set-Location -LiteralPath $roadRoot
$roadPython = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
$env:PYTHONPATH = $roadRoot
$env:TORCH_HOME = Join-Path $roadRoot 'artifacts\models\training\torch_hub'
$env:TEMP = Join-Path $roadRoot 'storage\detrac\tmp'
$env:TMP = $env:TEMP
# Python writes warnings/progress to stderr; with 'Stop' PowerShell 5 treats that
# as fatal (NativeCommandError). Exit codes are checked explicitly instead.
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:TORCH_HOME | Out-Null
$log = Join-Path $roadRoot ('storage\training\video-pilot-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')

"=== readiness check $(Get-Date -Format o)" | Tee-Object -FilePath $log
& $roadPython -m edge.train_temporal --manifest 'data/training/scfd-fight-pilot.json' --check 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { "CHECK FAILED - not training" | Tee-Object -FilePath $log -Append; exit 2 }

"=== video training $(Get-Date -Format o)" | Tee-Object -FilePath $log -Append
& $roadPython -m edge.train_video --manifest 'data/training/scfd-fight-pilot.json' --epochs 25 --batch 8 --seed 154 2>&1 | Tee-Object -FilePath $log -Append
"=== finished exit $LASTEXITCODE $(Get-Date -Format o)" | Tee-Object -FilePath $log -Append
