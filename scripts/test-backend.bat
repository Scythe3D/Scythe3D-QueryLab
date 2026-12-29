@echo off
setlocal EnableExtensions
cd /d "%~dp0..\backend"
if not exist ".venv\Scripts\python.exe" (
  echo Backend virtual environment is missing. Run scripts\install-dependencies.bat first.
  exit /b 1
)
".venv\Scripts\python.exe" -m pytest -q
endlocal
