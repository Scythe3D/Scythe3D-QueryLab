@echo off
setlocal EnableExtensions
cd /d "%~dp0..\frontend"
set "PATH=C:\Program Files\nodejs;%PATH%"
if not exist "node_modules" (
  echo Frontend dependencies are missing. Run scripts\install-dependencies.bat first.
  exit /b 1
)
call npm run typecheck
if errorlevel 1 exit /b 1
call npm run lint
if errorlevel 1 exit /b 1
call npm test
if errorlevel 1 exit /b 1
call npm run build
endlocal
