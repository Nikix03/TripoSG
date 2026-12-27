@echo off
setlocal
cd /d "%~dp0"

set "PYROOT=%~dp0.venv\Scripts"

if not exist "%PYROOT%\python.exe" (
    set "PYROOT=%~dp0..\.venv\Scripts"
)

if not exist "%PYROOT%\python.exe" (
    echo No se encontro el entorno Python de AETHRYX Studio.
    exit /b 1
)

if /I "%~1"=="--diagnostico" (
    "%PYROOT%\python.exe" -m aethryx_preflight
    exit /b
)

if /I "%~1"=="--debug" (
    "%PYROOT%\python.exe" app.py %2 %3 %4
    exit /b
)

if /I "%~1"=="--smoke-test" (
    "%PYROOT%\python.exe" app.py --smoke-test
    exit /b
)

start "" "%PYROOT%\pythonw.exe" AETHRYXStudio.py %*
