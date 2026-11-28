@echo off
rem ============================================================
rem  ReUse AI - builds the Android APK and puts it where the website serves it:
rem     website\public\downloads\ReUseAI.apk  (+ apk-info.json)
rem
rem    build-apk.bat                                 -> talks to REUSE_CLOUD_API_URL (gradle.properties)
rem    build-apk.bat http://10.0.2.2:8000/           -> local backend, Android emulator only
rem
rem  The APK is a DEBUG build signed with the local development key: fine for testing, not for a store.
rem ============================================================
setlocal
cd /d "%~dp0..\"
set "API_URL=%~1"
set "OUT=%~dp0..\mobile-android\app\build\outputs\apk\debug\app-debug.apk"
set "DEST_DIR=%~dp0..\website\public\downloads"
set "DEST=%DEST_DIR%\ReUseAI.apk"

if defined API_URL (
  powershell -NoProfile -Command "$u=$env:API_URL; if (($u.StartsWith('https://') -or $u.StartsWith('http://')) -and $u.EndsWith('/') -and -not ($u.ToCharArray() | Where-Object { 32,34,36,39,92 -contains [int]$_ })) { exit 0 } else { exit 1 }"
  if errorlevel 1 (
    echo [ERROR] The API URL must look like https://api.your-domain.com/  ^(with the final slash, no spaces or quotes^).
    goto :fail
  )
)

set "SDK=%ANDROID_HOME%"
if "%SDK%"=="" set "SDK=%LOCALAPPDATA%\Android\Sdk"
if not exist "%SDK%\platforms" (
  echo [ERROR] The APK cannot be compiled yet: Android SDK not found in "%SDK%".
  echo         Install Android Studio, open the mobile-android folder once, then run this script again.
  goto :fail
)
set "ANDROID_HOME=%SDK%"
if "%JAVA_HOME%"=="" if exist "C:\Program Files\Android\Android Studio\jbr\bin\java.exe" set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
if not exist "mobile-android\gradlew.bat" (
  echo [ERROR] mobile-android\gradlew.bat is missing.
  goto :fail
)

echo [*] Compiling the APK ^(the first time can take several minutes^)...
pushd mobile-android
if defined API_URL (
  call .\gradlew.bat assembleDebug --console=plain "-PREUSE_DEBUG_API_URL=%API_URL%"
) else (
  call .\gradlew.bat assembleDebug --console=plain
)
set "RC=%errorlevel%"
popd
if not "%RC%"=="0" (
  echo.
  echo [ERROR] The APK was NOT compiled - see the Gradle messages above.
  echo         The website keeps showing the previous file, if there was one.
  goto :fail
)
if not exist "%OUT%" (
  echo [ERROR] The build finished but "%OUT%" does not exist.
  goto :fail
)

if not exist "%DEST_DIR%" mkdir "%DEST_DIR%"
copy /y "%OUT%" "%DEST%" >nul
if errorlevel 1 (
  echo [ERROR] Could not copy the APK to "%DEST%".
  goto :fail
)
if not defined API_URL for /f "tokens=1,* delims==" %%a in ('findstr /b "REUSE_CLOUD_API_URL=" "mobile-android\gradle.properties"') do set "API_URL=%%b"
powershell -NoProfile -Command "$f=Get-Item -LiteralPath $env:DEST; [ordered]@{builtAt=(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'); sizeBytes=$f.Length; sha256=(Get-FileHash -LiteralPath $env:DEST -Algorithm SHA256).Hash.ToLower(); apiUrl=$env:API_URL} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $env:DEST_DIR 'apk-info.json') -Encoding ascii"

echo.
echo [OK] APK ready: website\public\downloads\ReUseAI.apk
echo      It connects to: %API_URL%
if "%API_URL%"=="http://10.0.2.2:8000/" echo      NOTE: that address works only in the Android emulator, NOT on a real phone.
if not defined NOPAUSE pause
exit /b 0

:fail
if not defined NOPAUSE pause
exit /b 1
