@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\crear_accesos_directos.ps1"
echo.
pause
