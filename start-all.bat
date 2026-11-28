@echo off
rem ============================================================
rem  ReUse AI - master launcher: backend + admin panel + Android emulator, each in its own window
rem ============================================================
setlocal
cd /d "%~dp0"
echo [*] Starting backend...
start "ReUse AI - Backend" cmd /k ""%~dp0scripts\start-backend.bat""
echo [*] Waiting for the API on port 8000 ^(up to ~3 minutes on first run^)...
set "UP="
for /l %%i in (1,1,60) do (
  if not defined UP (
    powershell -NoProfile -Command "try{if((Invoke-WebRequest http://127.0.0.1:8000/api/health -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200){exit 0}else{exit 1}}catch{exit 1}" >nul 2>nul
    if not errorlevel 1 (set "UP=1") else (timeout /t 3 >nul)
  )
)
if not defined UP echo [WARNING] The API did not answer in time - check the Backend window. Continuing anyway.
echo [*] Starting admin panel...
start "ReUse AI - Admin" cmd /k ""%~dp0scripts\start-admin.bat""
echo [*] Starting Android emulator...
start "ReUse AI - Emulator" cmd /k ""%~dp0scripts\start-emulator.bat""
echo Done. Each window runs independently. Use stop-all.bat to shut everything down.
timeout /t 5 >nul
