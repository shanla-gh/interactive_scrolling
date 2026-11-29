@echo off
rem Interactive Scrolling - install for this Windows user (no administrator rights needed).
rem Runs installer\install.ps1 from this folder. The script is shipped unsigned, so PowerShell
rem is told to run this one file; no system setting is changed.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\install.ps1" %*
echo.
pause
