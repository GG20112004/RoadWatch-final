@echo off
rem Double-click: freeze street fight test, train video model on SCFD+UCF reviewed windows,
rem then score ONCE on the frozen test (Claude, 19 Oct 2026). Log: storage\training\ucf-train-eval.log
title RoadWatch fight: finalize + train + frozen test - do not close until it says finished
set "ROOT=C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance"
set "PY=C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe"
cd /d "%ROOT%"
set "PYTHONPATH=%ROOT%"
set "TORCH_HOME=%ROOT%\artifacts\models\training\torch_hub"
set "TEMP=%ROOT%\storage\detrac\tmp"
set "TMP=%TEMP%"
set "PYTHONUNBUFFERED=1"
if not exist "%TEMP%" mkdir "%TEMP%"
set "LOG=%ROOT%\storage\training\ucf-train-eval.log"
echo === start %date% %time% > "%LOG%"
echo Running... progress is written to storage\training\ucf-train-eval.log
echo === finalize >> "%LOG%"
"%PY%" work\ucf_fight\finalize_reviewed.py >> "%LOG%" 2>&1
if errorlevel 1 goto failed
echo === readiness >> "%LOG%"
"%PY%" -m edge.train_temporal --manifest data/training/scfd-ucf-reviewed.json --check >> "%LOG%" 2>&1
if errorlevel 1 goto failed
echo === train >> "%LOG%"
"%PY%" -X faulthandler -m edge.train_video --manifest data/training/scfd-ucf-reviewed.json --epochs 25 --batch 8 --seed 154 >> "%LOG%" 2>&1
if errorlevel 1 goto failed
for /f "delims=" %%d in ('dir /b /ad /o-d "%ROOT%\artifacts\models\training\video_runs"') do (set "RUN=%%d" & goto haverun)
:haverun
echo === frozen test on run %RUN% >> "%LOG%"
"%PY%" -m edge.eval_video --run artifacts/models/training/video_runs/%RUN% --test data/evaluation/road-fight-test.json >> "%LOG%" 2>&1
echo === finished exit %errorlevel% %date% %time% >> "%LOG%"
goto done
:failed
echo === FAILED exit %errorlevel% %date% %time% >> "%LOG%"
:done
echo.
echo Finished. Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 25 -LiteralPath '%LOG%'"
pause
