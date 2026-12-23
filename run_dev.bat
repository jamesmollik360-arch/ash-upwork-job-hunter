@echo off
setlocal
title Nova Upwork Hunter (Dev Mode)
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 goto :fail
    echo [2/2] Installing dependencies from requirements.txt...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto :fail
)

echo Launching Nova Upwork Hunter (Native Desktop Window)...
".venv\Scripts\python.exe" desktop_app.py
goto :eof

:fail
echo [ERROR] Failed to prepare development environment.
pause
exit /b 1
