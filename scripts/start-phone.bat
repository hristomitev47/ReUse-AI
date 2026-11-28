@echo off
rem ============================================================
rem  ReUse AI - runs the app on a REAL Android phone connected with a USB cable
rem
rem    start-phone.bat            build the latest debug APK, install it and open the app
rem    start-phone.bat nobuild    only reconnect and open the installed app (much faster)
rem
rem  The phone reaches this PC's backend through the cable: "adb reverse" makes 127.0.0.1:8000 on the
rem  phone mean port 8000 on this PC. Run the script again after unplugging the cable.
rem  The release / cloud build still uses REUSE_CLOUD_API_URL from mobile-android\gradle.properties.
rem ============================================================
setlocal
title ReUse AI - Phone
cd /d "%~dp0..\"
set "API_URL=http://127.0.0.1:8000/"
set "APK=%~dp0..\mobile-android\app\build\outputs\apk\debug\app-debug.apk"

rem ---------- Android SDK ----------
set "SDK=%ANDROID_HOME%"
if "%SDK%"=="" set "SDK=%ANDROID_SDK_ROOT%"
if "%SDK%"=="" set "SDK=%LOCALAPPDATA%\Android\Sdk"
set "ADB=%SDK%\platform-tools\adb.exe"
if not exist "%ADB%" (
  echo [ERROR] adb.exe not found in "%SDK%\platform-tools". Install Android Studio or set ANDROID_HOME.
  goto :fail
)

rem ---------- the USB phone (emulators and Wi-Fi devices are ignored) ----------
"%ADB%" start-server >nul 2>nul
set "SERIAL="
set "STATE="
set /a COUNT=0
for /f "usebackq skip=1 tokens=1,2" %%a in (`"%ADB%" devices`) do call :consider "%%a" "%%b"

if %COUNT%==0 (
  echo [ERROR] No USB phone found.
  echo   1. Connect the phone with a data cable ^(some cables only charge^) and unlock it.
  echo   2. Settings ^> About phone: tap "OS version" or "Build number" 7 times to enable developer options.
  echo   3. Developer options: turn on "USB debugging".
  echo   4. On the phone choose "File transfer" as the USB mode, then run this script again.
  goto :fail
)
if %COUNT% GTR 1 (
  echo [ERROR] More than one USB phone is connected. Unplug all but one.
  goto :fail
)
if "%STATE%"=="unauthorized" (
  echo [ERROR] The phone has not allowed this computer yet.
  echo   Unlock it, accept the "Allow USB debugging?" window ^(tick "Always allow"^), then run this again.
  echo   No window? Developer options ^> "Revoke USB debugging authorizations", then reconnect the cable.
  goto :fail
)
if not "%STATE%"=="device" (
  echo [ERROR] The phone is "%STATE%". Reconnect the cable, try another USB port, then run this again.
  goto :fail
)
echo [*] Phone: %SERIAL%

rem ---------- backend ----------
call :api_up
if not defined UP (
  echo [*] The backend is not running - starting it in a new window...
  start "ReUse AI - Backend" cmd /k ""%~dp0start-backend.bat""
  for /l %%i in (1,1,90) do (
    if not defined UP (
      ping -n 3 127.0.0.1 >nul
      call :api_up
    )
  )
)
if not defined UP (
  echo [ERROR] The API does not answer on port 8000 - check the Backend window.
  goto :fail
)

"%ADB%" -s %SERIAL% reverse tcp:8000 tcp:8000 >nul
if errorlevel 1 (
  echo [ERROR] "adb reverse" failed. Reconnect the cable and run this again.
  goto :fail
)
echo [*] The phone now reaches this PC on 127.0.0.1:8000.

if /i "%~1"=="nobuild" goto :launch

rem ---------- build + install ----------
if "%JAVA_HOME%"=="" if exist "C:\Program Files\Android\Android Studio\jbr\bin\java.exe" set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
set "ANDROID_HOME=%SDK%"
if not exist "mobile-android\local.properties" call :local_properties
pushd mobile-android
echo [*] Building the app ^(the first build can take a few minutes^)...
call .\gradlew.bat assembleDebug --console=plain -q "-PREUSE_DEBUG_API_URL=%API_URL%"
set "RC=%errorlevel%"
popd
if not "%RC%"=="0" (
  echo [ERROR] Gradle build failed - see the messages above.
  goto :fail
)
echo [*] Installing on the phone...
echo [!] LOOK AT THE PHONE NOW: if it asks, tap "Install" before the countdown ends.
"%ADB%" -s %SERIAL% install -r "%APK%"
if errorlevel 1 (
  echo [ERROR] Installation failed. Keep the phone unlocked and accept any install prompt.
  echo   Xiaomi/HyperOS: Developer options ^> turn on "Install via USB".
  echo   INSTALL_FAILED_UPDATE_INCOMPATIBLE: uninstall ReUse AI on the phone first ^(signs you out^).
  goto :fail
)

:launch
"%ADB%" -s %SERIAL% shell pm path bg.reuseai.app >nul 2>nul
if errorlevel 1 (
  echo [ERROR] ReUse AI is not installed on the phone. Run start-phone.bat without "nobuild".
  goto :fail
)
"%ADB%" -s %SERIAL% shell am start -n bg.reuseai.app/.MainActivity >nul
if errorlevel 1 (
  echo [ERROR] Could not open the app. Unlock the phone and run: start-phone.bat nobuild
  goto :fail
)
echo [OK] ReUse AI is open on the phone. Keep the cable connected.
if not defined NOPAUSE pause
exit /b 0

:fail
if not defined NOPAUSE pause
exit /b 1

rem ---------------- helpers ----------------
:consider
set "ID=%~1"
if "%ID:~0,9%"=="emulator-" exit /b 0
if not "%ID%"=="%ID:_adb-tls=%" exit /b 0
echo %ID%| findstr /c:":" >nul && exit /b 0
set /a COUNT+=1
set "SERIAL=%ID%"
set "STATE=%~2"
exit /b 0

:api_up
set "UP="
powershell -NoProfile -Command "try{if((Invoke-WebRequest http://127.0.0.1:8000/health -UseBasicParsing -TimeoutSec 10).StatusCode -eq 200){exit 0}else{exit 1}}catch{exit 1}" >nul 2>nul
if not errorlevel 1 set "UP=1"
exit /b 0

:local_properties
set "SDKFWD=%SDK:\=/%"
> "mobile-android\local.properties" echo sdk.dir=%SDKFWD%
exit /b 0
