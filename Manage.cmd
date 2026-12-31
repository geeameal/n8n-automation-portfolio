@echo off
setlocal
if exist "%LOCALAPPDATA%\PersonalAgentDesk\Manage-Agents.cmd" (
    choice /C NA /M "Manage N = n8n or A = Personal Agent Desk"
    if errorlevel 2 (
        call "%LOCALAPPDATA%\PersonalAgentDesk\Manage-Agents.cmd"
        exit /b
    )
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Manage.ps1"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%
