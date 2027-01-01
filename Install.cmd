@echo off
setlocal
cd /d "%~dp0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install.ps1"
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" (
    start "" "http://localhost:5678"
    if exist "%~dp0Install-Agents.cmd" (
        choice /C YN /M "Also install Personal Agent Desk (requires existing QGIS)"
        if not errorlevel 2 call "%~dp0Install-Agents.cmd"
    )
)
if not "%RC%"=="0" echo Installation did not complete. Read the message above; rerunning is safe.
pause
exit /b %RC%
