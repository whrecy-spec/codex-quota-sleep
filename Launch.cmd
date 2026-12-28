@echo off
setlocal
if exist "%~dp0QuotaSleep.exe" (
  start "" "%~dp0QuotaSleep.exe"
  exit /b
)
where python >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.10+ with Tcl/Tk and add python to PATH.
  pause
  exit /b 1
)
python -I "%~dp0quota_sleep.py" gui
if errorlevel 1 pause
