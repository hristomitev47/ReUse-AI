@echo off
rem ============================================================
rem  ReUse AI - timestamped PostgreSQL backup into backups\ (pg_dump)
rem  Uses .tools\pgsql\bin or a system PostgreSQL. PostgreSQL must be running.
rem  Backups are AES-256-GCM encrypted (.sql.enc) with BACKUP_ENCRYPTION_KEY from backend-python\.env. Keep that key safe.
rem  Uploaded photos (backend-python\uploads) are NOT included - copy them separately.
rem ============================================================
setlocal
cd /d "%~dp0..\"
set "PY=%~dp0..\backend-python\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%~dp0..\scripts\db_backup.py" backup
set "RC=%errorlevel%"
if not defined NOPAUSE pause
exit /b %RC%
