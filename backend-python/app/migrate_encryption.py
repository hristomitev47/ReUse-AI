"""Идемпотентно криптиране на заварени (и току-що заредени демо) редове.

seed.sql и по-старите бази имат колони в чист вид. Тук те се криптират в новите колони и старите се ИЗТРИВАТ,
в една транзакция; после VACUUM FULL премахва мъртвите редове с чист текст от файловете на таблиците.
"""
import logging

from sqlalchemy import text

from . import crypto, photos
from .db import engine

log = logging.getLogger("reuse_ai.migrate")

# (таблица, ключ, стара колона, нова колона, колона за blind index)
COLUMNS = [
    ("users", "id", "email", "email_encrypted", "email_blind_index"),
    ("profiles", "user_id", "bio", "bio_encrypted", None),
    ("admin_applications", "id", "email", "email_encrypted", "email_blind_index"),
    ("admin_applications", "id", "reason", "reason_encrypted", None),
    ("admin_applications", "id", "experience", "experience_encrypted", None),
]


def _has_column(con, table: str, column: str) -> bool:
    return bool(con.execute(text(
        "SELECT 1 FROM information_schema.columns WHERE table_schema='public' AND table_name=:t AND column_name=:c"
    ), {"t": table, "c": column}).first())


def add_seed_staging_columns() -> None:
    """seed.sql пише в чисти колони; те се създават преди него и migrate() веднага ги маха."""
    with engine.begin() as con:
        con.exec_driver_sql("ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT")
        con.exec_driver_sql("ALTER TABLE profiles ADD COLUMN IF NOT EXISTS bio TEXT")


def migrate() -> None:
    touched: set[str] = set()
    with engine.begin() as con:
        for table, key, old, new, index in COLUMNS:  # имената са константи от този файл
            if not _has_column(con, table, old):
                continue
            rows = con.exec_driver_sql(f"SELECT {key}, {old} FROM {table} WHERE {old} IS NOT NULL").all()
            for row_id, value in rows:
                if table == "users" or old == "email":
                    value = value.strip().lower()
                values = {"v": crypto.encrypt_text(value, f"{table}.{new}"), "k": row_id}
                extra = ""
                if index:
                    extra, values["i"] = f", {index} = :i", crypto.blind_index(value)
                con.execute(text(f"UPDATE {table} SET {new} = :v{extra} WHERE {key} = :k"), values)
            con.exec_driver_sql(f"ALTER TABLE {table} DROP COLUMN {old}")
            touched.add(table)
        if _has_column(con, "email_verification_codes", "email"):
            con.exec_driver_sql("ALTER TABLE email_verification_codes DROP COLUMN email")
            touched.add("email_verification_codes")
        touched |= _migrate_photos(con)
    if touched:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as con:
            for table in sorted(touched):
                con.exec_driver_sql(f"VACUUM FULL {table}")
        log.info("Криптирани заварени данни в: %s", ", ".join(sorted(touched)))


def _migrate_photos(con) -> set[str]:
    """Стари некриптирани снимки: копие в uploads/private/; чистият файл остава само ако е в одобрена публикация."""
    rows = con.exec_driver_sql(
        "SELECT s.id, s.photo_url, EXISTS (SELECT 1 FROM hub_posts h JOIN ai_ideas a ON a.id = h.ai_idea_id "
        "WHERE a.scanned_item_id = s.id AND h.status IN ('approved','featured')) "
        "FROM scanned_items s WHERE s.photo_url LIKE '/uploads/%%' AND s.photo_file IS NULL"
    ).all()
    for scan_id, url, shared in rows:
        path = photos._public_path(url)
        if path is None or not path.exists():
            continue
        name = photos.store_private(path.read_bytes(), path.suffix.lstrip("."))
        if not shared:
            path.unlink()
        con.execute(text("UPDATE scanned_items SET photo_file = :f, public_photo_url = :p, photo_url = :u WHERE id = :i"),
                    {"f": name, "p": url if shared else None, "u": f"/api/scans/{scan_id}/photo", "i": scan_id})
    return set()
