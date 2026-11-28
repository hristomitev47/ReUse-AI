@echo off
rem Stops the backend, the admin panel and the portable PostgreSQL (the emulator is left running).
cd /d "%~dp0"
echo [*] Stopping the API on port 8000...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8000 " ^| findstr LISTENING') do taskkill /PID %%p /F >nul 2>nul
echo [*] Stopping the website dev server on port 5174...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":5174 " ^| findstr LISTENING') do taskkill /PID %%p /F >nul 2>nul
echo [*] Stopping the admin panel...
taskkill /IM electron.exe /F >nul 2>nul
if exist ".tools\pgsql\bin\pg_ctl.exe" (
  echo [*] Stopping portable PostgreSQL...
  ".tools\pgsql\bin\pg_ctl.exe" -D ".tools\pgdata" stop -m fast >nul 2>nul
)
where docker >nul 2>nul
if not errorlevel 1 docker compose stop postgres >nul 2>nul
echo Done.
timeout /t 3 >nul
