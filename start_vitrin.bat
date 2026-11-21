@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
pyw -3.14 -m vitrin_ai
if errorlevel 1 (
  echo.
  echo Vitrin could not start. Please check that Python 3.14 is installed.
  pause
)
