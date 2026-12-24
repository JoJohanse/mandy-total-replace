@echo off
setlocal EnableExtensions
title mandy-totalReplace installer
cd /d "%~dp0"

set "PS=powershell.exe"
where powershell.exe >nul 2>nul
if errorlevel 1 set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"

if not "%~1"=="" goto run_args

:menu
cls
echo ============================================================
echo   mandy-totalReplace - easy installer
echo ============================================================
echo.
echo   [1] Install voice replacement only        (recommended)
echo   [2] Install voice + Mandy Love model swap
echo   [3] Cancel
echo.
choice /c 123 /n /m "Choose 1-3: "
if errorlevel 3 goto cancel
if errorlevel 2 goto with_swap
goto voice_only

:with_swap
call :runps -WithModelSwap
exit /b %ERRORLEVEL%

:voice_only
call :runps
exit /b %ERRORLEVEL%

:run_args
call :runps %*
exit /b %ERRORLEVEL%

:runps
echo.
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" echo Installation finished successfully.
if not "%RC%"=="0" echo Installation failed with exit code %RC% - see install.log next to this file.
echo.
pause
exit /b %RC%

:cancel
echo Cancelled.
exit /b 0
