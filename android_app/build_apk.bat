@echo off
setlocal EnableDelayedExpansion
title Building Ash Upwork Job Hunter Android APK
cd /d "%~dp0"

set "BUILD_TYPE=%~1"
if "%BUILD_TYPE%"=="" set "BUILD_TYPE=release"

echo ============================================================
echo   Building Ash Upwork Job Hunter Android Companion APK
echo   BY JAMIL MOLLICK  (Mode: %BUILD_TYPE%)
echo ============================================================
echo.

REM Read APP_VERSION from parent version.py if available
set "APP_VER=1.2.0"
if exist "..\.venv\Scripts\python.exe" (
    for /f "delims=" %%v in ('"..\.venv\Scripts\python.exe" -c "import sys; sys.path.insert(0, '..'); import version; print(version.APP_VERSION)" 2^>nul') do set "APP_VER=%%v"
)
echo [1/3] Target Version: v%APP_VER%

REM Check Java / JDK 17+
where java >nul 2>&1
if errorlevel 1 (
    if exist "C:\Program Files\Android\Android Studio\jbr\bin\java.exe" (
        set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
        set "PATH=!JAVA_HOME!\bin;!PATH!"
    ) else (
        echo [ERROR] Java JDK 17 is not installed on this PC.
        echo         Install JDK 17 + Android Studio, OR push a git tag v%APP_VER% to GitHub
        echo         to build AshUpworkJobHunter_v%APP_VER%.apk automatically via GitHub Actions!
        exit /b 1
    )
)

REM Auto-detect Android SDK if ANDROID_HOME is not set
if not defined ANDROID_HOME (
    if exist "%LOCALAPPDATA%\Android\Sdk" set "ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk"
)
if not defined ANDROID_HOME (
    echo [ERROR] Android SDK not found in ANDROID_HOME or %LOCALAPPDATA%\Android\Sdk.
    echo         Push a git tag v%APP_VER% to let GitHub Actions build the APK in the cloud.
    exit /b 1
)

echo [2/3] Running Gradle build...
if /I "%BUILD_TYPE%"=="debug" (
    set "GRADLE_TASK=assembleDebug"
    set "SRC_APK=app\build\outputs\apk\debug\app-debug.apk"
) else (
    set "GRADLE_TASK=assembleRelease"
    set "SRC_APK=app\build\outputs\apk\release\app-release.apk"
)

if exist "gradlew.bat" (
    call gradlew.bat %GRADLE_TASK% -PappVersion=%APP_VER%
) else (
    where gradle >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Neither gradlew.bat nor system gradle was found.
        exit /b 1
    )
    call gradle %GRADLE_TASK% -PappVersion=%APP_VER%
)
if errorlevel 1 (
    echo [ERROR] Gradle build failed. Check output above.
    exit /b 1
)

if not exist "%SRC_APK%" (
    if exist "app\build\outputs\apk\release\app-release-unsigned.apk" (
        set "SRC_APK=app\build\outputs\apk\release\app-release-unsigned.apk"
    )
)
if not exist "%SRC_APK%" (
    echo [ERROR] Expected APK not found at "%SRC_APK%".
    exit /b 1
)

echo [3/3] Copying APK to output folder...
if not exist "output" mkdir "output"
set "OUT_APK=output\AshUpworkJobHunter_v%APP_VER%.apk"
copy /Y "%SRC_APK%" "%OUT_APK%" >nul

echo.
echo ============================================================
echo   SUCCESS! Android APK created at:
echo   %~dp0%OUT_APK%
echo ============================================================
echo.
endlocal
