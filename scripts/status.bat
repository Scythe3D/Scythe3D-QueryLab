@echo off
setlocal EnableExtensions
call "%~dp0health-check.bat" 8020
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:5175' -TimeoutSec 5 -UseBasicParsing; if ($r.StatusCode -eq 200) { Write-Output 'QueryLab frontend is reachable'; exit 0 } } catch { Write-Error 'QueryLab frontend is not reachable'; exit 1 }"
endlocal
