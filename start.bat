@echo off
rem Double-click to start Handwriting Simulator (or:  start.bat my-project.json  /  start.bat --check).
rem It runs start.ps1 with the script policy relaxed for this one run only; no setting on the computer is changed.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 (
    echo.
    echo The program did not start. Read the message above.
    pause
)
