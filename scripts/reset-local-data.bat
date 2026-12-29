@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
if exist "%ROOT%\backend\data-e2e" rmdir /s /q "%ROOT%\backend\data-e2e"
echo Removed QueryLab E2E runtime data. Normal app data was not changed.
endlocal
