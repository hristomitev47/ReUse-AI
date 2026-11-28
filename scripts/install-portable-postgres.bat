@echo off
rem ============================================================
rem  Optional: downloads a portable PostgreSQL 16 (official EDB binaries, ~340 MB)
rem  into .tools\pgsql and initialises a cluster in .tools\pgdata.
rem  No admin rights, nothing is installed system-wide. Run once, then start-backend.bat.
rem ============================================================
setlocal
cd /d "%~dp0..\"
set "TOOLS=%~dp0..\.tools"
if exist "%TOOLS%\pgsql\bin\initdb.exe" goto :init
if not exist "%TOOLS%" mkdir "%TOOLS%"
echo [*] Downloading PostgreSQL 16 binaries ^(~340 MB^)...
curl -L -o "%TOOLS%\pg.zip" "https://get.enterprisedb.com/postgresql/postgresql-16.4-1-windows-x64-binaries.zip"
if errorlevel 1 (
  echo [ERROR] Download failed.
  pause
  exit /b 1
)
echo [*] Extracting...
tar -xf "%TOOLS%\pg.zip" -C "%TOOLS%"
del "%TOOLS%\pg.zip"
:init
if exist "%TOOLS%\pgdata\PG_VERSION" (
  echo [i] Cluster already exists.
  goto :done
)
echo [*] Initialising cluster...
> "%TOOLS%\pw.txt" echo|set /p="reuse_ai_pass"
"%TOOLS%\pgsql\bin\initdb.exe" -D "%TOOLS%\pgdata" -U reuse_ai -A scram-sha-256 -E UTF8 --pwfile="%TOOLS%\pw.txt"
del "%TOOLS%\pw.txt"
:done
echo [OK] Done. Now run start-backend.bat
pause
