@echo off
rem ============================================================
rem  ReUse AI - restore a backup (psql). REPLACES the current database.
rem    restore-db.bat                      -> newest backups\reuse_ai_*.sql.enc
rem    restore-db.bat backups\file.sql.enc     -> a specific backup
rem    add --yes to skip the "type RESTORE" prompt
rem  The current data is saved to backups\pre_restore_*.sql first.
rem  Only restore files you created yourself (the SQL is executed as is).
rem ============================================================
setlocal
cd /d "%~dp0..\"
set "PY=%~dp0..\backend-python\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%~dp0..\scripts\db_backup.py" restore %*
set "RC=%errorlevel%"
if not defined NOPAUSE pause
exit /b %RC%
