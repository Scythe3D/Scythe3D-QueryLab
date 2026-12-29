@echo off
setlocal EnableExtensions
echo Stopping QueryLab listeners on ports 8020, 8021, 5175, and 5176...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":8020 .*LISTENING"') do taskkill /PID %%a /F >nul 2>nul
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":8021 .*LISTENING"') do taskkill /PID %%a /F >nul 2>nul
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":5175 .*LISTENING"') do taskkill /PID %%a /F >nul 2>nul
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":5176 .*LISTENING"') do taskkill /PID %%a /F >nul 2>nul
echo Done.
endlocal
