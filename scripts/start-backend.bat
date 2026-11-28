@echo off
rem ============================================================
rem  ReUse AI - starts PostgreSQL + the FastAPI backend (port 8000)
rem  1) creates .venv and installs requirements (again when requirements.txt changes)
rem  2) creates backend-python\.env with a random JWT_SECRET (first run only)
rem  3) PostgreSQL - skipped when DATABASE_URL is a cloud database (Neon); otherwise first match wins:
rem       a) already listening on 127.0.0.1:5432  -> used as is
rem       b) Docker available                     -> docker compose up -d
rem       c) portable PostgreSQL in .tools\pgsql  -> started from .tools\pgdata
rem  4) schema.sql + seed.sql are applied by the backend (idempotent)
rem ============================================================
setlocal
set PYTHONIOENCODING=utf-8
title ReUse AI - Backend
cd /d "%~dp0..\"
set "ROOT=%~dp0..\"
set "BACK=%~dp0..\backend-python"
set "PGBIN=%~dp0..\.tools\pgsql\bin"
set "PGDATA=%~dp0..\.tools\pgdata"

rem ---------- Python ----------
where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found in PATH. Install Python 3.11+ from python.org
  pause
  exit /b 1
)
if not exist "%BACK%\.venv\Scripts\python.exe" (
  echo [*] Creating virtual environment...
  python -m venv "%BACK%\.venv"
  if errorlevel 1 (
    echo [ERROR] Could not create .venv
    pause
    exit /b 1
  )
)
set "PY=%BACK%\.venv\Scripts\python.exe"
rem Reinstall when requirements.txt changed since the last successful install
fc /b "%BACK%\requirements.txt" "%BACK%\.venv\.deps_ok" >nul 2>nul
if errorlevel 1 (
  echo [*] Installing dependencies...
  "%PY%" -m pip install -q -r "%BACK%\requirements.txt"
  if errorlevel 1 (
    echo [ERROR] pip install failed
    pause
    exit /b 1
  )
  copy /y "%BACK%\requirements.txt" "%BACK%\.venv\.deps_ok" >nul
)

rem ---------- .env ----------
rem Creates .env on the first run and adds any missing secrets/encryption keys (existing values are kept).
"%PY%" "%ROOT%scripts\make_env.py"
if errorlevel 1 (
  echo [ERROR] Could not create or update .env
  pause
  exit /b 1
)

rem ---------- PostgreSQL ----------
rem A cloud DATABASE_URL (e.g. Neon) needs no local PostgreSQL: db_target.py exits with 10 then.
"%PY%" "%ROOT%scripts\db_target.py"
if errorlevel 10 goto db_init
rem A portable server in .tools\ is handled by the helper: it must ANSWER, and is restarted if it hangs.
if exist "%PGBIN%\pg_ctl.exe" if exist "%PGDATA%\PG_VERSION" call :portable_pg
if not defined PG_OK call :pg_up
if not defined PG_OK (
  where docker >nul 2>nul
  if not errorlevel 1 (
    echo [*] Starting PostgreSQL with Docker Compose...
    docker compose up -d postgres
    call :wait_pg
  )
)
if not defined PG_OK (
  echo.
  echo [ERROR] PostgreSQL is not available on 127.0.0.1:5432. Options:
  echo   - install Docker Desktop and run this script again, or
  echo   - install PostgreSQL 16 and set DATABASE_URL in backend-python\.env, or
  echo   - run install-portable-postgres.bat once ^(no admin rights needed^)
  pause
  exit /b 1
)

rem ---------- DB init + API ----------
:db_init
cd /d "%BACK%"
"%PY%" -m app.init_db
if errorlevel 1 (
  echo.
  echo [ERROR] Database initialisation failed - see the message above.
  pause
  exit /b 1
)
echo.
echo [*] API running at http://127.0.0.1:8000   ^(docs: /docs^)
echo     Admin login details: CREDENTIALS.txt
rem Hardened uvicorn options live in backend-python\app\serve.py (localhost only unless API_HOST is set)
"%PY%" -m app.serve
pause
exit /b 0

rem ---------------- helpers ----------------
:pg_up
set "PG_OK="
powershell -NoProfile -Command "try{$c=New-Object Net.Sockets.TcpClient;$c.Connect('127.0.0.1',5432);$c.Close();exit 0}catch{exit 1}" >nul 2>nul
if not errorlevel 1 set "PG_OK=1"
exit /b 0

:wait_pg
for /l %%i in (1,1,30) do (
  call :pg_up
  if defined PG_OK exit /b 0
  timeout /t 2 >nul
)
exit /b 0

:portable_pg
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\scripts\start_postgres.ps1"
if errorlevel 1 exit /b 0
set "PG_OK=1"
set "PGPASSWORD=reuse_ai_pass"
"%PGBIN%\psql.exe" -h 127.0.0.1 -U reuse_ai -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='reuse_ai'" | findstr 1 >nul
if errorlevel 1 (
  echo [*] Creating database reuse_ai...
  "%PGBIN%\createdb.exe" -h 127.0.0.1 -U reuse_ai reuse_ai
)
exit /b 0
