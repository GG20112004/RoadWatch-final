@echo off
rem Double-click: SCFD fight pilot with pretrained video model (Claude, 19 Oct 2026).
rem Plain cmd (not PowerShell) so Python's stderr is logged instead of aborting the run.
rem Live log (open it in VS Code to watch): storage\training\video-pilot-freeze3.log
title RoadWatch video-model fight pilot (freeze3) - do not close until it says finished
set "ROOT=C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance"
set "PY=C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe"
cd /d "%ROOT%"
set "PYTHONPATH=%ROOT%"
set "TORCH_HOME=%ROOT%\artifacts\models\training\torch_hub"
set "TEMP=%ROOT%\storage\detrac\tmp"
set "TMP=%TEMP%"
set "PYTHONUNBUFFERED=1"
if not exist "%TEMP%" mkdir "%TEMP%"
set "LOG=%ROOT%\storage\training\video-pilot-freeze3.log"
echo === start %date% %time% > "%LOG%"
echo Running... progress is written to storage\training\video-pilot-freeze3.log
"%PY%" -m edge.train_temporal --manifest data/training/scfd-fight-pilot.json --check >> "%LOG%" 2>&1
if errorlevel 1 (
  echo CHECK FAILED - not training >> "%LOG%"
  goto done
)
"%PY%" -X faulthandler -m edge.train_video --manifest data/training/scfd-fight-pilot.json --epochs 25 --batch 8 --seed 154 --freeze 3 --lr 3e-4 --patience 8 >> "%LOG%" 2>&1
echo === finished exit %errorlevel% %date% %time% >> "%LOG%"
:done
echo.
echo Finished. Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 15 -LiteralPath '%LOG%'"
pause
