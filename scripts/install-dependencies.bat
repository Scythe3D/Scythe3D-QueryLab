@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
cd /d "%ROOT%\"

set "PYEXE=python"
where python >nul 2>nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
  ) else (
    echo Python was not found on PATH or in the expected local install location.
    exit /b 1
  )
)

cd /d "%ROOT%\backend"
if not exist ".venv\Scripts\python.exe" (
  echo Creating backend virtual environment...
  "%PYEXE%" -m venv .venv
  if errorlevel 1 exit /b 1
)
echo Installing backend dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 exit /b 1

cd /d "%ROOT%\frontend"
set "PATH=C:\Program Files\nodejs;%PATH%"
where npm >nul 2>nul
if errorlevel 1 (
  echo npm was not found. Install Node.js or add C:\Program Files\nodejs to PATH.
  exit /b 1
)
call npm install
if errorlevel 1 exit /b 1
echo Dependency installation complete.
endlocal
