@echo off
rem ============================================================
rem  ReUse AI - starts the Android emulator, forwards port 8000, builds + installs + launches the app
rem  Usage: start-emulator.bat [AVD_name]
rem ============================================================
setlocal enabledelayedexpansion
title ReUse AI - Android Emulator
cd /d "%~dp0..\"

rem ---------- Android SDK ----------
set "SDK=%ANDROID_HOME%"
if "%SDK%"=="" set "SDK=%ANDROID_SDK_ROOT%"
if "%SDK%"=="" set "SDK=%LOCALAPPDATA%\Android\Sdk"
set "EMU=%SDK%\emulator\emulator.exe"
set "ADB=%SDK%\platform-scripts\adb.exe"
if not exist "%EMU%" (
  echo [ERROR] emulator.exe not found in "%SDK%". Set ANDROID_HOME.
  pause
  exit /b 1
)
if not exist "%ADB%" (
  echo [ERROR] adb.exe not found in "%SDK%\platform-tools".
  pause
  exit /b 1
)

rem ---------- adb key (needed so the emulator is "authorized") ----------
if not exist "%USERPROFILE%\.android\adbkey.pub" if exist "%USERPROFILE%\.android\adbkey" (
  "%ADB%" pubkey "%USERPROFILE%\.android\adbkey" > "%USERPROFILE%\.android\adbkey.pub"
)

rem ---------- AVD ----------
rem A dedicated, empty AVD is used so ReUse AI never mixes with your other projects.
rem Pass another AVD name as the first argument to override.
set "AVD=%~1"
if not defined AVD (
  set "AVD=ReUseAI_Phone"
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\scripts\make_avd.ps1" -Name ReUseAI_Phone
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
echo [*] Using AVD: !AVD!

rem ---------- start emulator if not running ----------
"%ADB%" start-server >nul 2>nul
set "RUNNING="
for /f "usebackq delims=" %%d in (`powershell -NoProfile -Command "if ((& '%ADB%' devices) -match '^emulator-') { 'yes' }"`) do set "RUNNING=%%d"
if not defined RUNNING (
  echo [*] Launching the emulator window...
  start "" "%EMU%" -avd "!AVD!" -no-snapshot-save
)
echo [*] Waiting for the device...
"%ADB%" wait-for-device
:bootwait
set "BOOT="
for /f "usebackq delims=" %%b in (`powershell -NoProfile -Command "& '%ADB%' shell getprop sys.boot_completed 2>$null"`) do set "BOOT=%%b"
if not "!BOOT:~0,1!"=="1" (
  timeout /t 3 >nul
  goto :bootwait
)
echo [*] Android is booted.

rem ---------- port forward ----------
"%ADB%" reverse tcp:8000 tcp:8000
echo [*] adb reverse tcp:8000 done ^(the app also uses 10.0.2.2:8000^)

rem ---------- build + install ----------
if not exist "mobile-android\gradlew.bat" (
  echo.
  echo [i] mobile-android\gradlew.bat is missing.
  echo     Open the mobile-android folder in Android Studio once and let Gradle sync, then run this script again.
  pause
  exit /b 0
)
if "%JAVA_HOME%"=="" if exist "C:\Program Files\Android\Android Studio\jbr\bin\java.exe" set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
set "ANDROID_HOME=%SDK%"
if not exist "mobile-android\local.properties" (
  set "SDKFWD=%SDK:\=/%"
  > "mobile-android\local.properties" echo sdk.dir=!SDKFWD!
)
pushd mobile-android
echo [*] Building and installing the app ^(first build can take a few minutes^)...
rem LOCAL=emulator talks to the backend on this PC; remove the property to use the cloud API
call .\gradlew.bat installDebug "-PREUSE_DEBUG_API_URL=http://10.0.2.2:8000/"
if errorlevel 1 (
  echo [ERROR] Gradle build failed - see the messages above.
  popd
  pause
  exit /b 1
)
popd
"%ADB%" shell am start -n bg.reuseai.app/.MainActivity
echo [OK] ReUse AI is running on the emulator.
timeout /t 5 >nul
