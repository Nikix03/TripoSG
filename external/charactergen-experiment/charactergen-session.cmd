@echo off
set "EXPERIMENT_ROOT=%~dp0"
set "HF_HOME=%EXPERIMENT_ROOT%hf_cache"
set "HF_HUB_CACHE=%HF_HOME%\hub"
set "HF_ASSETS_CACHE=%HF_HOME%\assets"

if not exist "%HF_HUB_CACHE%" mkdir "%HF_HUB_CACHE%" >nul
if not exist "%HF_ASSETS_CACHE%" mkdir "%HF_ASSETS_CACHE%" >nul

if defined HF_TOKEN_PATH if exist "%HF_TOKEN_PATH%" goto token_ready
set "HF_TOKEN_PATH="
if exist "%USERPROFILE%\.cache\huggingface\token" (
    set "HF_TOKEN_PATH=%USERPROFILE%\.cache\huggingface\token"
) else if exist "%USERPROFILE%\.huggingface\token" (
    set "HF_TOKEN_PATH=%USERPROFILE%\.huggingface\token"
) else (
    set "HF_TOKEN_PATH=%HF_HOME%\token"
)

:token_ready
if /I "%~1"=="login" (
    "%EXPERIMENT_ROOT%runtime\Scripts\huggingface-cli.exe" login
    if errorlevel 1 exit /b 1
)

"%EXPERIMENT_ROOT%runtime\Scripts\python.exe" "%EXPERIMENT_ROOT%check-hf-access.py"
if errorlevel 4 exit /b 4
if errorlevel 3 exit /b 3
if errorlevel 2 exit /b 2
if errorlevel 1 exit /b 1

if /I "%~1"=="check" exit /b 0
if not "%~1"=="" if /I not "%~1"=="login" (
    echo Usage: charactergen-session.cmd [login^|check]
    exit /b 2
)

cd /d "%EXPERIMENT_ROOT%"
cmd /K
