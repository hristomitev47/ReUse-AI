@echo off
rem ============================================================
rem  ReUse AI - builds the Android APK and puts it where the website serves it:
rem     website\public\downloads\ReUseAI.apk  (+ apk-info.json)
rem
rem    build-apk.bat                                   -> cloud: REUSE_CLOUD_API_URL from gradle.properties
rem    build-apk.bat https://your-api.onrender.com/    -> cloud: that address
rem    build-apk.bat http://10.0.2.2:8000/             -> local test build, NOT copied to the website
rem
rem  The APK is a DEBUG build signed with this PC's development key: fine for sharing a test version,
rem  not for a store. Keep %USERPROFILE%\.android\debug.keystore - updates must be signed with it.
rem ============================================================
setlocal
cd /d "%~dp0..\"
set "ARG=%~1"
set "OUT=%~dp0..\mobile-android\app\build\outputs\apk\debug\app-debug.apk"
set "DEST_DIR=%~dp0..\website\public\downloads"
set "DEST=%DEST_DIR%\ReUseAI.apk"
rem Cloudflare (Workers and Pages) refuses files over 25 MiB; GitHub refuses over 100 MB.
set "MAX_BYTES=26214400"

set "API_URL=%ARG%"
if not defined API_URL for /f "tokens=1,* delims==" %%a in ('findstr /b /c:"REUSE_CLOUD_API_URL=" "mobile-android\gradle.properties"') do set "API_URL=%%b"
if not defined API_URL (
  echo [ERROR] REUSE_CLOUD_API_URL is missing from mobile-android\gradle.properties.
  goto :fail
)
powershell -NoProfile -Command "$u=$env:API_URL; if (($u.StartsWith('https://') -or $u.StartsWith('http://')) -and $u.EndsWith('/') -and -not ($u.ToCharArray() | Where-Object { 32,34,36,39,92 -contains [int]$_ })) { exit 0 } else { exit 1 }"
if errorlevel 1 (
  echo [ERROR] The API URL must look like https://api.your-domain.com/  ^(with the final slash, no spaces or quotes^).
  goto :fail
)
set "PUBLISH="
if /i "%API_URL:~0,8%"=="https://" set "PUBLISH=1"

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

echo [*] Compiling the APK for %API_URL% ^(the first time can take several minutes^)...
pushd mobile-android
rem An empty REUSE_DEBUG_API_URL makes sure no local address can slip into a cloud build.
if defined PUBLISH (
  call .\gradlew.bat assembleDebug --console=plain "-PREUSE_CLOUD_API_URL=%API_URL%" "-PREUSE_DEBUG_API_URL="
) else (
  call .\gradlew.bat assembleDebug --console=plain "-PREUSE_DEBUG_API_URL=%API_URL%"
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

if not defined PUBLISH (
  echo.
  echo [OK] Local test APK: mobile-android\app\build\outputs\apk\debug\app-debug.apk
  echo      It connects to %API_URL% and was NOT copied to the website.
  goto :done
)

powershell -NoProfile -Command "$n=(Get-Item -LiteralPath $env:OUT).Length; Write-Host ('[*] APK size: {0:N1} MiB (limit 25 MiB)' -f ($n/1MB)); if ($n -ge [int]$env:MAX_BYTES) { exit 1 }"
if errorlevel 1 (
  echo [ERROR] The APK is too big for Cloudflare ^(25 MiB per file^). NOT copied to the website.
  echo         Host it elsewhere ^(e.g. a GitHub Release^) or make it smaller ^(release build with minify^).
  goto :fail
)

if not exist "%DEST_DIR%" mkdir "%DEST_DIR%"
copy /y "%OUT%" "%DEST%" >nul
if errorlevel 1 (
  echo [ERROR] Could not copy the APK to "%DEST%".
  goto :fail
)
powershell -NoProfile -Command "$f=Get-Item -LiteralPath $env:DEST; [ordered]@{builtAt=(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'); sizeBytes=$f.Length; sha256=(Get-FileHash -LiteralPath $env:DEST -Algorithm SHA256).Hash.ToLower(); apiUrl=$env:API_URL} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $env:DEST_DIR 'apk-info.json') -Encoding ascii"
echo [OK] APK ready: website\public\downloads\ReUseAI.apk
echo      It connects to: %API_URL%

echo [*] Checking that the server answers ^(a sleeping Render service can take a minute^)...
powershell -NoProfile -Command "try{ if((Invoke-RestMethod ($env:API_URL + 'health') -TimeoutSec 90).status -eq 'ok'){exit 0} }catch{}; exit 1" >nul 2>nul
if errorlevel 1 (
  echo.
  echo [WARNING] %API_URL%health does NOT answer.
  echo           DO NOT publish this APK yet. Passwords would go to whoever owns that address.
  echo           Deploy the API first; if Render gives it another address, run:  build-apk.bat https://THAT-ADDRESS/
) else (
  echo [OK] The server answers.
)

:done
if not defined NOPAUSE pause
exit /b 0

:fail
if not defined NOPAUSE pause
exit /b 1
