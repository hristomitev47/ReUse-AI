from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings

# Работи и с облачен PostgreSQL (Neon): sslmode=require идва от DATABASE_URL.
engine = create_engine(
    get_settings().database_url,
    pool_pre_ping=True,   # "заспала" serverless база: мъртвата връзка се подменя вместо грешка
    pool_recycle=280, pool_size=5, max_overflow=5, pool_timeout=30,
    # connect_timeout покрива събуждането; без server-side prepare (pooler-ът на Neon не го поддържа)
    connect_args={"connect_timeout": 20, "prepare_threshold": None},
)


@event.listens_for(engine, "connect")
def _timeouts(dbapi_connection, _record):
    # SET след свързване: pooler-ът на Neon отхвърля параметрите "options" при свързване.
    with dbapi_connection.cursor() as cursor:
        cursor.execute("SET statement_timeout = '15s'")
        cursor.execute("SET lock_timeout = '10s'")
    dbapi_connection.commit()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
