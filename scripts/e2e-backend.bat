@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
cd /d "%ROOT%\backend"
if not exist ".venv\Scripts\python.exe" exit /b 1
if exist "%ROOT%\backend\data-e2e" rmdir /s /q "%ROOT%\backend\data-e2e"
set "QUERYLAB_BACKEND_PORT=8021"
set "QUERYLAB_DATA_DIRECTORY=%ROOT%\backend\data-e2e"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8021
