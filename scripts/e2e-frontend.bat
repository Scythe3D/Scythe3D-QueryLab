@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
cd /d "%ROOT%\frontend"
set "PATH=C:\Program Files\nodejs;%PATH%"
if not exist "node_modules" exit /b 1
set "QUERYLAB_API_TARGET=http://127.0.0.1:8021"
call npm run build
if errorlevel 1 exit /b 1
call npx vite preview --host 127.0.0.1 --port 5176 --strictPort
