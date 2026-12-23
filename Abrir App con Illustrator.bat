@echo off
setlocal
set "LAB=%~dp0"
set "APP=%LAB%app-escritorio"
set "PYW=%LAB%.venv\Scripts\pythonw.exe"
if not exist "%PYW%" (
    echo No se encontro el entorno Python del laboratorio:
    echo   %PYW%
    echo.
    echo Crea el entorno con:
    echo   py -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r app-escritorio\requeriments.txt
    pause
    exit /b 1
)
if not exist "%APP%\tk.py" (
    echo No se encontro la aplicacion en:
    echo   %APP%
    pause
    exit /b 1
)
cd /d "%APP%"
start "" "%PYW%" tk.py
exit /b 0
