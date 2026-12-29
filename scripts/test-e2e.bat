@echo off
setlocal EnableExtensions
cd /d "%~dp0..\frontend"
set "PATH=C:\Program Files\nodejs;%PATH%"
if not exist "node_modules" (
  echo Frontend dependencies are missing. Run scripts\install-dependencies.bat first.
  exit /b 1
)
set "QUERYLAB_E2E_URL=http://127.0.0.1:5176"
call npm run test:e2e
endlocal
