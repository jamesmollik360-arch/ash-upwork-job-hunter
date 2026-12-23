@echo off
setlocal EnableDelayedExpansion
title Building Ash Upwork Job Hunter Windows Installer
cd /d "%~dp0"

echo ============================================================
echo   Building Standalone Windows Installer
echo   Ash Upwork Job Hunter (By Jamil Mollick)
echo ============================================================
echo.

echo [1/4] Closing any running app instances...
taskkill /F /IM AshUpworkJobHunter.exe >nul 2>&1
taskkill /F /IM NovaUpworkHunter.exe >nul 2>&1

if not exist ".venv\Scripts\python.exe" (
    echo [1b/4] Creating Python virtual environment and installing dependencies...
    python -m venv .venv
    if errorlevel 1 goto :fail
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto :fail
)

echo [2/4] Syncing version.json from version.py...
for /f "delims=" %%v in ('".venv\Scripts\python.exe" installer\sync_version.py') do set "APP_VER=%%v"
if not defined APP_VER goto :fail
echo       Version: v%APP_VER%

echo.
echo [3/4] Running PyInstaller (--onedir --noconsole)...
".venv\Scripts\pyinstaller.exe" --noconfirm --clean AshUpworkJobHunter.spec
if errorlevel 1 goto :fail

echo.
echo [4/4] Locating Inno Setup Compiler (ISCC.exe)...
set "ISCC="
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC for /f "delims=" %%i in ('where ISCC.exe 2^>nul') do set "ISCC=%%i"

if not defined ISCC (
    echo [ERROR] Inno Setup ISCC.exe not found!
    echo         Install via: winget install --id JRSoftware.InnoSetup -e
    goto :fail
)

echo       Using: "%ISCC%"
"%ISCC%" "/DMyAppVersion=%APP_VER%" "installer\AshUpworkJobHunter.iss"
if errorlevel 1 goto :fail

set "OUT_EXE=%~dp0installer\output\AshUpworkJobHunter_Setup_v%APP_VER%.exe"
if not exist "%OUT_EXE%" (
    echo [ERROR] Expected installer not found at "%OUT_EXE%".
    goto :fail
)

echo.
echo ============================================================
echo   SUCCESS! Standalone Windows Installer created at:
echo   %OUT_EXE%
echo ============================================================
echo.

if exist "..\AppUpdateHelper\tools\publish_helper.py" (
    echo Generating AppUpdateHelper manifest.json snippet + SHA-256...
    ".venv\Scripts\python.exe" "..\AppUpdateHelper\tools\publish_helper.py" "%OUT_EXE%" --id ash_upwork_job_hunter --name "Ash Upwork Job Hunter" --exe-name "AshUpworkJobHunter.exe" --inno-app-id "{B4E7F2A9-3C18-4D65-9E41-7A2F8B6C0D19}_is1" --version "%APP_VER%" --url "https://github.com/jamesmollik360-arch/ash-upwork-job-hunter/releases/download/v%APP_VER%/AshUpworkJobHunter_Setup_v%APP_VER%.exe" --changelog "Phase 2 (v1.2.0): Dynamic read-only Upwork MCP tool discovery, Job Post Attachments, Proposal Status Tracker (15m poll + Windows toast alerts), Winning Proposals (Hired) auto-capture, Daily Account & Chat Sync with $0 local past-work link extraction, Dark Mode, and Hind Siliguri Bangla font."
)
goto :eof

:fail
echo.
echo [ERROR] Installer build failed. Check the output above.
exit /b 1
