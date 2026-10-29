@echo off
rem Double-click: download remaining UCF Fighting/Assault videos (Claude, 19 Oct 2026).
rem Log: storage\training\ucf-extra-download.log
title RoadWatch UCF extra download - do not close until it says finished
set "ROOT=C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance"
set "PY=C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe"
cd /d "%ROOT%"
set "PYTHONPATH=%ROOT%"
set "PYTHONUNBUFFERED=1"
set "LOG=%ROOT%\storage\training\ucf-extra-download.log"
echo === start %date% %time% > "%LOG%"
echo Running... progress is written to storage\training\ucf-extra-download.log
"%PY%" -X faulthandler work\ucf_fight\download_more_ucf.py >> "%LOG%" 2>&1
echo === finished exit %errorlevel% %date% %time% >> "%LOG%"
echo.
echo Finished. Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 25 -LiteralPath '%LOG%'"
pause
