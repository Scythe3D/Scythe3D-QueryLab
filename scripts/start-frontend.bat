@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
cd /d "%ROOT%\frontend"
set "PATH=C:\Program Files\nodejs;%PATH%"
where npm >nul 2>nul
if errorlevel 1 (
  echo npm was not found. Install Node.js or add it to PATH.
  exit /b 1
)
if not exist "node_modules" (
  echo node_modules is missing. Run scripts\install-dependencies.bat first.
  exit /b 1
)
if not defined QUERYLAB_API_TARGET set "QUERYLAB_API_TARGET=http://127.0.0.1:8020"
echo Starting QueryLab frontend on http://127.0.0.1:5175
call npm run dev -- --host 127.0.0.1 --port 5175 --strictPort
