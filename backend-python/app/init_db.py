"""Идемпотентно прилагане на database/schema.sql и database/seed.sql. Безопасно е да се пуска при всеки старт."""
import logging
from pathlib import Path

import psycopg
from sqlalchemy.exc import OperationalError

from .bootstrap import ensure_admin
from .config import BASE_DIR, get_settings
from .db import engine
from .migrate_encryption import add_seed_staging_columns, migrate

log = logging.getLogger("reuse_ai.init_db")
DB_DIR = BASE_DIR.parent / "database"


def _run_script(path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    raw = engine.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.execute(sql)  # без параметри -> позволява няколко израза; няма потребителски вход
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def _is_empty() -> bool:
    with engine.connect() as con:
        return not con.exec_driver_sql("SELECT EXISTS (SELECT 1 FROM users)").scalar_one()


def _no_settings() -> bool:
    with engine.connect() as con:
        return not con.exec_driver_sql("SELECT EXISTS (SELECT 1 FROM system_settings)").scalar_one()


def init_db(seed: bool | None = None) -> None:
    if seed is None:  # демо акаунтите са с общи пароли — никога в production
        seed = get_settings().app_env != "production"
    try:
        _run_script(DB_DIR / "schema.sql")
        # Само в празна база: изтрит профил не бива да "възкръсва" при следващ старт.
        if seed and _is_empty():
            add_seed_staging_columns()
            _run_script(DB_DIR / "seed.sql")
        if _no_settings():  # справочни данни: във всяка среда, само веднъж
            _run_script(DB_DIR / "reference.sql")
        migrate()  # криптира демо/заварени редове и маха колоните в чист вид
    except (OperationalError, psycopg.OperationalError) as e:
        raise RuntimeError(
            "Няма връзка с PostgreSQL. Провери DATABASE_URL в backend-python/.env и дали базата работи "
            "(docker compose up -d или локален PostgreSQL)."
        ) from e
    ensure_admin()
    log.info("Базата е готова (схема + начални данни).")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    print("OK: базата е инициализирана.")
