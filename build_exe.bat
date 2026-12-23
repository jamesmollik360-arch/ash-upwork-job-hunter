@echo off
setlocal
title Building Ash Upwork Job Hunter (--onedir)
cd /d "%~dp0"

echo ============================================================
echo   Building Ash Upwork Job Hunter (--onedir --noconsole)
echo   BY JAMIL MOLLICK
echo ============================================================
echo.

echo [0/3] Closing any running AshUpworkJobHunter.exe / NovaUpworkHunter.exe...
taskkill /F /IM AshUpworkJobHunter.exe >nul 2>&1
taskkill /F /IM NovaUpworkHunter.exe >nul 2>&1

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating isolated Python virtual environment...
    python -m venv .venv
    if errorlevel 1 goto :fail
)

echo [2/3] Installing/updating dependencies and PyInstaller...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo [3/3] Building dist\AshUpworkJobHunter\ (--onedir --noconsole)...
".venv\Scripts\pyinstaller.exe" --noconfirm --clean AshUpworkJobHunter.spec
if errorlevel 1 goto :fail

echo.
echo ============================================================
echo   SUCCESS! Built standalone app folder at:
echo   %~dp0dist\AshUpworkJobHunter\AshUpworkJobHunter.exe
echo ============================================================
goto :eof

:fail
echo.
echo [ERROR] Build failed. Check the messages above.
exit /b 1
