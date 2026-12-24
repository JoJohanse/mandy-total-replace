@echo off
setlocal EnableExtensions
title mandy-totalReplace uninstaller
cd /d "%~dp0"

set "PS=powershell.exe"
where powershell.exe >nul 2>nul
if errorlevel 1 set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"

echo.
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo Uninstall failed with exit code %RC% - see the messages above.
pause
exit /b %RC%
