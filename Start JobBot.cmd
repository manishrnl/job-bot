@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-dashboard.ps1"
if errorlevel 1 (
  echo.
  echo Startup failed. See the message above or output\dashboard logs.
  pause
)
