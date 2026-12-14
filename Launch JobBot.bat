@echo off
setlocal

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" -Launch
if errorlevel 1 (
  echo.
  echo Setup or startup failed. Review the error above and try again.
  pause
  exit /b 1
)
