@echo off
setlocal EnableExtensions
set "PORT=8020"
if not "%~1"=="" set "PORT=%~1"
powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:%PORT%/api/health' -TimeoutSec 5; Write-Output ('QueryLab health: ' + $r.status); exit 0 } catch { Write-Error 'QueryLab backend is not healthy'; exit 1 }"
endlocal
