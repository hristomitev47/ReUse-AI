"""Архивиране и възстановяване на PostgreSQL базата с pg_dump / psql (ползва се от backup-db.bat и restore-db.bat).

    python tools/db_backup.py backup
    python tools/db_backup.py restore [файл.sql.enc] [--yes]

Архивите са криптирани с AES-256-GCM (BACKUP_ENCRYPTION_KEY). Чистият SQL минава само през паметта —
не се записва на диска. Стари некриптирани .sql файлове все още могат да се възстановят.

Връзката се взима от DATABASE_URL (средата, после backend-python/.env). Паролата се подава само чрез PGPASSWORD,
никога на командния ред. ВНИМАНИЕ: възстановяването изпълнява SQL файла — ползвай само свои архиви.
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend-python" / "scripts"))
import encrypt_backup  # noqa: E402

BACKUP_DIR = ROOT / "backups"
DEFAULT_URL = "postgresql+psycopg://reuse_ai:reuse_ai_pass@127.0.0.1:5432/reuse_ai"
COMPLETE_MARKER = "PostgreSQL database dump complete"


class BackupError(Exception):
    pass


def database_url() -> str:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    env = ROOT / "backend-python" / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.strip().startswith("DATABASE_URL="):
                return line.split("=", 1)[1].strip().strip("\"'")
    return DEFAULT_URL


def find_tool(name: str) -> str:
    """Първо преносимият PostgreSQL в .tools, после PATH, после системна инсталация (най-новата)."""
    exe = f"{name}.exe" if os.name == "nt" else name
    portable = ROOT / ".tools" / "pgsql" / "bin" / exe
    if portable.exists():
        return str(portable)
    if found := shutil.which(name):
        return found
    base = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    for candidate in sorted(base.glob(f"*/bin/{exe}"), key=lambda p: int(p.parts[-3]) if p.parts[-3].isdigit() else 0, reverse=True):
        return str(candidate)
    raise BackupError(f"Не намирам {name}. Инсталирай PostgreSQL или пусни install-portable-postgres.bat.")


def _connection(url: str) -> tuple[list[str], dict[str, str], str]:
    parts = urlsplit(url)
    db = unquote(parts.path.lstrip("/"))
    if not db:
        raise BackupError("DATABASE_URL не съдържа име на база.")
    args = ["-h", parts.hostname or "127.0.0.1", "-p", str(parts.port or 5432), "-d", db]
    if parts.username:
        args += ["-U", unquote(parts.username)]
    env = dict(os.environ, PGCLIENTENCODING="UTF8", PGCONNECT_TIMEOUT="10")
    if parts.password:
        env["PGPASSWORD"] = unquote(parts.password)
    query = parse_qs(parts.query)
    for key, variable in (("sslmode", "PGSSLMODE"), ("channel_binding", "PGCHANNELBINDING")):  # облачна база (Neon)
        if query.get(key):
            env[variable] = query[key][0]
    return args, env, db


def _run(command: list[str], env: dict[str, str], data: bytes | None = None) -> bytes:
    result = subprocess.run(command, env=env, input=data, capture_output=True, timeout=600)
    if result.returncode != 0:
        raise BackupError(result.stderr.decode("utf-8", "replace").strip()[-2000:] or f"код {result.returncode}")
    return result.stdout


def backup(url: str, out_dir: Path = BACKUP_DIR, prefix: str = "reuse_ai", snapshot: str | None = None) -> Path:
    args, env, _ = _connection(url)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target, n = out_dir / f"{prefix}_{stamp}.sql.enc", 1
    while target.exists():
        n += 1
        target = out_dir / f"{prefix}_{stamp}_{n}.sql.enc"
    command = [find_tool("pg_dump"), *args, "--no-owner", "--no-privileges", "--encoding=UTF8"]
    if snapshot:
        command.append(f"--snapshot={snapshot}")
    partial = target.with_suffix(".partial")
    try:
        encrypt_backup.load_key()  # преди pg_dump: без ключ не се прави никакъв архив
        partial.write_bytes(encrypt_backup.encrypt(_run(command, env)))
        partial.replace(target)  # непълен файл никога не изглежда като валиден архив
    except encrypt_backup.BackupCryptoError as e:
        raise BackupError(str(e)) from e
    finally:
        partial.unlink(missing_ok=True)
    return target


def read_dump(file: Path) -> bytes:
    """Чистият SQL (в паметта). Вдига BackupError при подправен файл или грешен ключ."""
    data = file.read_bytes()
    if data.startswith(encrypt_backup.MAGIC):
        try:
            data = encrypt_backup.decrypt(data)
        except encrypt_backup.BackupCryptoError as e:
            raise BackupError(str(e)) from e
    return data


def is_complete_dump(data: bytes) -> bool:
    return COMPLETE_MARKER.encode() in data[-4096:]


def restore(url: str, file: Path) -> None:
    """Заменя схемата public с тази от архива в ЕДНА транзакция — при грешка нищо не се променя."""
    if not file.is_file():
        raise BackupError(f"Няма такъв файл: {file}")
    sql = read_dump(file)
    if not is_complete_dump(sql):
        raise BackupError(f"{file.name} не изглежда като пълен архив от pg_dump — отказвам да трия базата.")
    args, env, _ = _connection(url)
    command = [find_tool("psql"), *args, "-X", "-q", "-v", "ON_ERROR_STOP=1", "--single-transaction"]
    for statement in (
        "SET lock_timeout = '10s'",
        "SET client_min_messages = warning",
        "DROP SCHEMA IF EXISTS public CASCADE",
        "CREATE SCHEMA public AUTHORIZATION pg_database_owner",
        "GRANT USAGE ON SCHEMA public TO PUBLIC",
        "COMMENT ON SCHEMA public IS 'standard public schema'",
    ):
        command += ["-c", statement]
    _run([*command, "-f", "-"], env, sql)


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:  # няма кой да отговори -> отказ
        return ""


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="ReUse AI database backup/restore")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("backup")
    r = sub.add_parser("restore")
    r.add_argument("file", nargs="?", type=Path, help="default: the newest reuse_ai_*.sql.enc in backups/")
    r.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    ns = parser.parse_args(argv)

    try:
        url = database_url()
        _, _, db = _connection(url)
        if ns.command == "backup":
            path = backup(url)
            print(f"[OK] Backup of '{db}' saved to {path} ({path.stat().st_size} bytes)")
            return 0

        file = ns.file
        if file is None:
            candidates = sorted(BACKUP_DIR.glob("reuse_ai_*.sql.enc"), key=lambda p: p.stat().st_mtime)
            if not candidates:
                raise BackupError("No backups found in backups/. Run backup-db.bat first.")
            file = candidates[-1]
        print(f"This REPLACES everything in database '{db}' with: {file}")
        print("Stop the API first (stop-all.bat stops PostgreSQL too - just close the backend window).")
        if not ns.yes and _ask("Type RESTORE to continue: ") != "RESTORE":
            print("Cancelled. Nothing was changed.")
            return 1
        safety = backup(url, prefix="pre_restore")
        print(f"[*] Current data saved first to {safety}")
        restore(url, file.resolve())
        print(f"[OK] Database '{db}' restored from {file.name}")
        return 0
    except (BackupError, subprocess.TimeoutExpired, OSError) as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
