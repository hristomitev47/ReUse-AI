@echo off
rem ============================================================
rem  ReUse AI - starts the Electron admin panel (backend must be running on port 8000)
rem ============================================================
setlocal
title ReUse AI - Admin Panel
cd /d "%~dp0..\admin-electron"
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
rem Electron binary is downloaded by npm; repair if missing
if not exist "node_modules\electron\dist\electron.exe" (
  echo [*] Downloading Electron binary...
  call node node_modules\electron\install.js
)
echo [*] Building and starting the admin panel...
call npm start
if errorlevel 1 pause
