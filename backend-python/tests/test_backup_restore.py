"""ИСТИНСКИ тест за архивиране и възстановяване с pg_dump / psql.

1. Архивира ЖИВАТА база (само четене), възстановява я във временна база и сравнява всеки ред.
2. Репетира надграждането на схемата върху това копие — старите данни остават непроменени.
3. Пуска backup-db.bat / restore-db.bat върху временна база: изтрити и променени данни се връщат.
Временните бази и файлове се изтриват накрая. Живата база никога не се променя.
"""
import os
import secrets
import subprocess
from pathlib import Path

import psycopg
import pytest

import db_backup
from conftest import LIVE_DATABASE_URL, ROOT, create_database, drop_database, server_connection
from sqlalchemy.engine import make_url

SCHEMA = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
SEED = "".join((ROOT / "database" / n).read_text(encoding="utf-8") for n in ("seed.sql", "reference.sql"))
PROFILE_SQL = "SELECT u.*, p.* FROM users u LEFT JOIN profiles p ON p.user_id = u.id ORDER BY u.id"


def load_demo(con) -> None:
    con.execute(SCHEMA)
    con.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT")  # както init_db преди seed.sql
    con.execute("ALTER TABLE profiles ADD COLUMN IF NOT EXISTS bio TEXT")
    con.execute(SEED)


def connect(url: str) -> psycopg.Connection:
    u = make_url(url)
    return psycopg.connect(host=u.host, port=u.port or 5432, user=u.username, password=u.password, dbname=u.database,
                           connect_timeout=5)


def tables(con) -> list[str]:
    return [r[0] for r in con.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")]


def fingerprint(con) -> dict[str, tuple[int, str | None]]:
    """Брой редове + хеш на СЪДЪРЖАНИЕТО за всяка таблица."""
    out = {}
    for t in tables(con):
        query = psycopg.sql.SQL("SELECT count(*), md5(string_agg(x::text, '|' ORDER BY x::text)) FROM {} x").format(psycopg.sql.Identifier(t))
        out[t] = con.execute(query).fetchone()
    return out


@pytest.fixture
def temp_db():
    names = []

    def make() -> str:
        name = f"reuse_ai_restore_check_{secrets.token_hex(4)}"
        names.append(name)
        return create_database(name)

    yield make
    for name in names:
        drop_database(name)
    with server_connection() as con:
        left = con.execute("SELECT datname FROM pg_database WHERE datname LIKE 'reuse_ai_restore_check_%'").fetchall()
    assert left == []


def test_live_database_backup_restores_identically(temp_db, tmp_path):
    live_name = make_url(LIVE_DATABASE_URL).database
    with server_connection() as con:
        if not con.execute("SELECT 1 FROM pg_database WHERE datname=%s", (live_name,)).fetchone():
            pytest.skip(f"живата база '{live_name}' още не е създадена")

    with connect(LIVE_DATABASE_URL) as live:
        # pg_dump и сравнението виждат ЕДИН И СЪЩ моментен снимък, дори ако API-то пише в момента.
        live.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        snapshot = live.execute("SELECT pg_export_snapshot()").fetchone()[0]
        dump = db_backup.backup(LIVE_DATABASE_URL, out_dir=tmp_path, snapshot=snapshot)
        expected = fingerprint(live)
        expected_profiles = live.execute(PROFILE_SQL).fetchall()
        live.rollback()

    raw = dump.read_bytes()
    assert dump.name.startswith("reuse_ai_") and dump.name.endswith(".sql.enc") and raw.startswith(b"RAIBK1")
    assert b"CREATE TABLE" not in raw and b"@example" not in raw  # архивът е нечетим
    assert db_backup.is_complete_dump(db_backup.read_dump(dump))
    target = temp_db()
    db_backup.restore(target, dump)

    with connect(target) as restored:
        actual = fingerprint(restored)
        assert actual == expected
        assert restored.execute(PROFILE_SQL).fetchall() == expected_profiles
    rows = {t: n for t, (n, _) in expected.items()}
    print(f"\n    live backup: {dump.stat().st_size} bytes, {len(rows)} tables, {sum(rows.values())} rows, "
          f"{len(expected_profiles)} user profiles identical after restore\n    rows per table: {rows}")
    assert rows["users"] == rows["profiles"] == len(expected_profiles) > 0

    # Репетиция на надграждането: новата схема (2 пъти) върху копие на истинските данни.
    with connect(target) as upgraded:
        cursor = upgraded.execute(PROFILE_SQL)
        before = cursor.fetchall()
        # Всяка ЗАВАРЕНА колона трябва да остане същата; надграждането може само да добавя нови.
        names = [f"u.{c.name}" for c in cursor.description]
        split = len(upgraded.execute("SELECT * FROM users LIMIT 0").description)
        names = names[:split] + [n.replace("u.", "p.", 1) for n in names[split:]]
        same_columns = f"SELECT {', '.join(names)} FROM users u LEFT JOIN profiles p ON p.user_id = u.id ORDER BY u.id"
        for _ in range(2):
            upgraded.execute(SCHEMA)
        upgraded.commit()
        assert upgraded.execute(same_columns).fetchall() == before
        assert {"ai_usage_logs", "idempotency_keys", "email_verification_codes", "admin_applications"} <= set(tables(upgraded))
        assert upgraded.execute("SELECT count(*) FROM pg_constraint WHERE conname LIKE 'ck\\_%%' AND NOT convalidated").fetchone()[0] == 0


def bat(name: str, url: str, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, DATABASE_URL=url, NOPAUSE="1")
    # както в документацията: от папката на проекта, с относителни пътища
    return subprocess.run(["cmd", "/c", f".\\scripts\\{name}", *args], cwd=ROOT, env=env, capture_output=True, timeout=120,
                          stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")


@pytest.mark.skipif(os.name != "nt", reason=".bat скриптовете са за Windows")
def test_bat_scripts_recover_lost_data(temp_db):
    url = temp_db()
    with connect(url) as con:
        load_demo(con)
    with connect(url) as con:
        original = fingerprint(con)
    existing = set(db_backup.BACKUP_DIR.glob("*.sql.enc"))
    try:
        done = bat("backup-db.bat", url)
        assert done.returncode == 0, done.stdout + done.stderr
        (dump,) = set(db_backup.BACKUP_DIR.glob("*.sql.enc")) - existing

        with connect(url) as con:  # "катастрофа": изтрити и променени данни + нова таблица
            con.execute("DELETE FROM hub_posts")
            con.execute("UPDATE profiles SET display_name = 'Повреден'")
            con.execute("CREATE TABLE leftover (x uuid REFERENCES profiles(user_id))")

        relative = str(dump.relative_to(ROOT))
        refused = bat("restore-db.bat", url, relative)  # без потвърждение нищо не се пипа
        assert refused.returncode != 0 and "Type RESTORE to continue" in refused.stdout
        assert "Cancelled. Nothing was changed." in refused.stdout
        with connect(url) as con:
            assert con.execute("SELECT count(*) FROM hub_posts").fetchone()[0] == 0

        restored = bat("restore-db.bat", url, relative, "--yes")
        assert restored.returncode == 0, restored.stdout + restored.stderr
        with connect(url) as con:
            assert fingerprint(con) == original
        assert any(p.name.startswith("pre_restore_") for p in set(db_backup.BACKUP_DIR.glob("*.sql.enc")) - existing)
    finally:
        for created in set(db_backup.BACKUP_DIR.glob("*.sql.enc")) - existing:
            created.unlink()


def test_broken_or_foreign_files_are_refused_and_nothing_changes(temp_db, tmp_path):
    url = temp_db()
    with connect(url) as con:
        load_demo(con)
    with connect(url) as con:
        original = fingerprint(con)

    truncated = tmp_path / "truncated.sql"
    full = db_backup.backup(url, out_dir=tmp_path)
    truncated.write_bytes(db_backup.read_dump(full)[: len(db_backup.read_dump(full)) // 2])
    tampered = tmp_path / "tampered.sql.enc"
    blob = bytearray(full.read_bytes())
    blob[len(blob) // 2] ^= 1
    tampered.write_bytes(bytes(blob))
    failing = tmp_path / "failing.sql"
    failing.write_text("SELECT no_such_function();\n-- PostgreSQL database dump complete\n", encoding="utf-8")

    for bad in (truncated, tampered, tmp_path / "missing.sql", failing):
        with pytest.raises(db_backup.BackupError):
            db_backup.restore(url, bad)
        with connect(url) as con:
            assert fingerprint(con) == original  # DROP SCHEMA се отменя от транзакцията


def test_password_is_never_on_the_command_line(monkeypatch, tmp_path):
    seen = []

    def fake_run(command, env, data=None):
        seen.append((command, env))
        return b"x"

    monkeypatch.setattr(db_backup, "_run", fake_run)
    db_backup.backup("postgresql+psycopg://user:p%40ss-secret@127.0.0.1:5432/db", out_dir=tmp_path)
    command, env = seen[0]
    assert not any("p@ss-secret" in part or "p%40ss" in part for part in command) and env["PGPASSWORD"] == "p@ss-secret"
