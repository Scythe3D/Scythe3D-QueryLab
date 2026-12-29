@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
cd /d "%ROOT%\backend"

set "PYEXE=python"
where python >nul 2>nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
  ) else (
    echo Python was not found.
    exit /b 1
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Backend virtual environment is missing. Run scripts\install-dependencies.bat first.
  exit /b 1
)
".venv\Scripts\python.exe" -c "import fastapi" >nul 2>nul
if errorlevel 1 (
  echo Installing backend requirements...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 exit /b 1
)
if not defined QUERYLAB_BACKEND_PORT set "QUERYLAB_BACKEND_PORT=8020"
echo Starting QueryLab API on http://127.0.0.1:%QUERYLAB_BACKEND_PORT%
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port %QUERYLAB_BACKEND_PORT%
