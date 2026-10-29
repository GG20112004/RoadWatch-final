@echo off
rem Double-click to run the SCFD fight training pilot (Claude, 19 Oct 2026).
rem Log: storage\training\scfd-pilot-run.log
title RoadWatch SCFD fight pilot - do not close until it says finished
powershell -NoProfile -ExecutionPolicy Bypass -NoExit -File "%~dp0run_scfd_pilot.ps1"
