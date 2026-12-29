@echo off
setlocal EnableExtensions
echo Starting QueryLab backend and frontend in separate windows...
start "QueryLab Backend" cmd /k "%~dp0start-backend.bat"
timeout /t 2 /nobreak >nul
start "QueryLab Frontend" cmd /k "%~dp0start-frontend.bat"
echo QueryLab is starting. Frontend: http://127.0.0.1:5175  Backend health: http://127.0.0.1:8020/api/health
endlocal
