@echo off
rem ============================================================
rem  ReUse AI - public website (development server) on http://localhost:5174
rem  /api requests are forwarded to the backend on port 8000 (start-backend.bat).
rem ============================================================
setlocal
title ReUse AI - Website
cd /d "%~dp0..\website"
where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js was not found. Install Node 20+ from nodejs.org
  pause
  exit /b 1
)
if not exist node_modules (
  echo [*] Installing dependencies...
  call npm install
  if errorlevel 1 (
    echo [ERROR] npm install failed
    pause
    exit /b 1
  )
)
if not exist "public\downloads\ReUseAI.apk" echo [i] No APK yet - the download button stays hidden until you run build-apk.bat
echo [*] Website: http://localhost:5174   ^(start-backend.bat gives it live numbers and the admin form^)
call npm run dev
pause
