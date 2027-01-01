@echo off
setlocal
cd /d "%~dp0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0agents\windows\Install-Agents.ps1"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Agent installation did not complete. Read the message above; existing data is not reset.
pause
exit /b %RC%
