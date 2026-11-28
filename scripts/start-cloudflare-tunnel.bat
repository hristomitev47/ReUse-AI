@echo off
rem ============================================================
rem  ReUse AI - public HTTPS address for the local API through Cloudflare Tunnel (no open router ports).
rem  Start the backend first (start-backend.bat). Install cloudflared once:
rem      winget install --id Cloudflare.cloudflared
rem
rem  QUICK tunnel (this script): random https://xxxx.trycloudflare.com address, changes every start.
rem  PERMANENT named tunnel (needs a domain in your Cloudflare account):
rem      cloudflared tunnel login
rem      cloudflared tunnel create reuse-ai
rem      cloudflared tunnel route dns reuse-ai api.your-domain.com
rem      cloudflared tunnel run --url http://127.0.0.1:8000 --http-host-header localhost reuse-ai
rem
rem  Before real use set in backend-python\.env:  APP_ENV=production, TRUST_CLOUDFLARE_HEADERS=true,
rem  TURNSTILE_SECRET_KEY, SMTP_PASSWORD, a strong database password, PUBLIC_API_URL=<the public address>.
rem ============================================================
setlocal
title ReUse AI - Cloudflare Tunnel
cd /d "%~dp0..\"
where cloudflared >nul 2>nul
if errorlevel 1 (
  echo [ERROR] cloudflared is not installed. Run:  winget install --id Cloudflare.cloudflared
  echo         then open a NEW window and run this script again.
  pause
  exit /b 1
)
findstr /b /c:"APP_ENV=production" "backend-python\.env" >nul 2>nul
if errorlevel 1 (
  echo.
  echo [WARNING] APP_ENV is not "production". The tunnel makes this computer's API reachable by ANYONE.
  echo           In development mode the demo accounts exist, login codes are printed to the console
  echo           and /docs is open.
  set "ANSWER="
  set /p "ANSWER=Type YES to expose it anyway: "
  call :confirm
  if errorlevel 1 exit /b 1
)
findstr /b /c:"TRUST_CLOUDFLARE_HEADERS=true" "backend-python\.env" >nul 2>nul
if errorlevel 1 echo [i] TRUST_CLOUDFLARE_HEADERS is not true: all visitors share ONE rate limit.
echo [*] Starting the tunnel - copy the https://....trycloudflare.com address below.
echo     Website: VITE_API_BASE_URL=that address     Phone APK: build-apk.bat that-address/
cloudflared tunnel --url http://127.0.0.1:8000 --http-host-header localhost
pause
exit /b 0

:confirm
if /i "%ANSWER%"=="YES" exit /b 0
echo Cancelled.
exit /b 1
