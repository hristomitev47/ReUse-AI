"""Обща настройка на тестовете.

* Работят върху ОТДЕЛНА база `reuse_ai_test` (създава се и се трие), на същия PostgreSQL сървър.
* Всяка настройка е зададена изрично, за да не влияе локалният backend-python/.env.
* Истински AI доставчик НИКОГА не се вика: ai._call е заменен, освен ако тестът не поиска друго.
"""
import base64
import io
import json
import os
import secrets
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT / "scripts"))

from db_target import is_local  # noqa: E402

TEST_DB = "reuse_ai_test"
LOCAL_DATABASE_URL = "postgresql+psycopg://reuse_ai:reuse_ai_pass@127.0.0.1:5432/reuse_ai"


def pick_database(configured: str | None) -> str:
    """Тестовете създават и трият бази: само на PostgreSQL на този компютър, никога в облака (Neon)."""
    return configured if configured and is_local(configured) else LOCAL_DATABASE_URL


LIVE_DATABASE_URL = pick_database(os.environ.get("DATABASE_URL") or dotenv_values(BACKEND / ".env").get("DATABASE_URL"))
_live = make_url(LIVE_DATABASE_URL)
TEST_DATABASE_URL = _live.set(database=TEST_DB).render_as_string(hide_password=False)
UPLOAD_DIR = Path(tempfile.mkdtemp(prefix="reuse_ai_uploads_"))

TEST_ENV = {
    "DATABASE_URL": TEST_DATABASE_URL,
    "APP_ENV": "development",
    "JWT_SECRET": secrets.token_urlsafe(48),
    # еднократни ключове за тази тестова сесия
    "DATA_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    "BLIND_INDEX_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    "BACKUP_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    "TURNSTILE_SECRET_KEY": "",
    "TRUST_CLOUDFLARE_HEADERS": "false",
    "CORS_ORIGIN_PATTERNS": "",
    "STORAGE_MODE": "local",
    "BREVO_API_KEY": "",
    "EMAIL_WEBHOOK_URL": "",
    "EMAIL_WEBHOOK_SECRET": "",
    "ADMIN_BOOTSTRAP_PASSWORD": "",
    "RENDER_EXTERNAL_HOSTNAME": "",
    "RENDER_EXTERNAL_URL": "",
    "JWT_EXPIRE_MINUTES": "60",
    "CORS_ORIGINS": "http://localhost:5173",
    "ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
    "TRUSTED_PROXIES": "",
    "AI_PROVIDER": "gemini",
    "AI_MODEL": "test-vision-model",
    "ANTHROPIC_API_KEY": "",
    "OPENAI_API_KEY": "",
    "GEMINI_API_KEY": "",
    "AI_TIMEOUT_SECONDS": "25",
    "MAX_USER_SCANS_PER_DAY": "15",
    "MAX_GLOBAL_AI_CALLS_PER_DAY": "200",
    "MAX_MONTHLY_AI_SPEND_EUR": "10",
    "AI_COST_PER_CALL_EUR": "0.01",
    "UPLOAD_DIR": str(UPLOAD_DIR),
    "MAX_UPLOAD_MB": "5",
    # щедри лимити; тестовете за 429 ги свиват изрично
    "RATE_LOGIN_PER_MIN": "1000",
    "RATE_LOGIN_FAILURES_PER_15MIN": "1000",
    "RATE_REGISTER_PER_10MIN": "10000",
    "RATE_FEED_PER_MIN": "10000",
    "RATE_POST_PER_MIN": "1000",
    "RATE_WRITE_PER_MIN": "1000",
    "RATE_SCAN_PER_MIN": "1000",
    "CACHE_TTL_SECONDS": "30",
    "BODY_READ_TIMEOUT_SECONDS": "30",
    # ИМЕЙЛИ: тестовете никога не използват истинската парола или SMTP сървър.
    "SMTP_PASSWORD": "",
    "SMTP_HOST": "smtp.invalid",
    "SMTP_USER": "reuseai.project@gmail.com",
    "EMAIL_FROM": "ReUse AI <reuseai.project@gmail.com>",
    "ADMIN_CONTACT_EMAIL": "reuseai.project@gmail.com",
    "PUBLIC_API_URL": "http://testserver",
    "LOCAL_ONLY_EMAIL_DOMAINS": "example.com,example.net,example.org,example.bg,reuseai.bg",
    "SKIP_ADMIN_EMAIL_CODE": "false",
    "CODE_TTL_MINUTES": "10",
    "CODE_RESEND_COOLDOWN_SECONDS": "60",
    "MAX_CODES_PER_HOUR": "5",
    "RATE_VERIFY_PER_MIN": "10000",
    "RATE_PUBLIC_PER_MIN": "10000",
    "RATE_MEDIA_PER_MIN": "10000",
    "RATE_ADMIN_REQUEST_PER_HOUR": "10000",
    "MAX_ADMIN_REQUEST_EMAILS_PER_DAY": "10000",
}
os.environ.update(TEST_ENV)


def server_connection(database: str = "postgres") -> psycopg.Connection:
    return psycopg.connect(
        host=_live.host or "127.0.0.1", port=_live.port or 5432, user=_live.username, password=_live.password,
        dbname=database, autocommit=True, connect_timeout=5,
    )


def create_database(name: str) -> str:
    """Празна временна база; връща SQLAlchemy URL. Само имена с reuse_ai_ и маркер за тест."""
    assert name.startswith("reuse_ai_") and name != _live.database
    with server_connection() as con:
        con.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        con.execute(f'CREATE DATABASE "{name}" TEMPLATE template0 ENCODING \'UTF8\'')
    return _live.set(database=name).render_as_string(hide_password=False)


def drop_database(name: str) -> None:
    assert name.startswith("reuse_ai_") and name != _live.database
    with server_connection() as con:
        con.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


try:
    create_database(TEST_DB)
except psycopg.OperationalError as e:  # без тихо пропускане — тестовете са безсмислени без база
    raise pytest.UsageError(f"PostgreSQL не отговаря. Пусни start-backend.bat (или pg_ctl start). {e}")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import ai, email_service  # noqa: E402
from app.cache import cache  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.ratelimit import limiter  # noqa: E402

REAL_AI_CALL = ai._call


def bidx(email: str) -> str:
    """Имейлите са криптирани в SQL — тестовете търсят по blind index, като приложението."""
    from app.crypto import blind_index

    return blind_index(email)
REAL_DISPATCH = email_service.dispatch
PASSWORD = "Passw0rd-test"


def fake_ai_json(**overrides) -> str:
    data = {
        "title": "Тестов стол", "category": "furniture", "materials": ["дърво"], "repairability": 8,
        "safety_flags": [], "summary": "Здрав стол.",
        "repair_steps": [{"text": "Стегни винтовете.", "tool": "Отвертка"}],
        "upcycle_ideas": [{"title": f"Идея {i}", "description": "Описание", "difficulty": "easy", "est_minutes": 30,
                           "required_tools": []} for i in range(1, 4)],
        "disposal_tip": "Подари го.",
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


@pytest.fixture(scope="session")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    engine.dispose()
    drop_database(TEST_DB)
    shutil.rmtree(UPLOAD_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def isolation(client, monkeypatch):
    limiter.reset()
    cache.clear()
    with engine.begin() as con:
        con.execute(text("DELETE FROM ai_usage_logs"))
        con.execute(text("DELETE FROM idempotency_keys"))

    def forbidden(*_args, **_kwargs):
        raise AssertionError("тест се опита да извика истински AI доставчик")

    monkeypatch.setattr(ai, "_call", forbidden)


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Всички имейли отиват тук вместо към SMTP."""
    sent = []

    def capture(mail):
        sent.append(mail)
        return True

    monkeypatch.setattr(email_service, "dispatch", capture)
    return sent


def last_code(outbox, email: str) -> str:
    return next(m.dev_code for m in reversed(outbox) if m.to == email.lower() and m.dev_code)


@pytest.fixture
def settings(monkeypatch):
    """settings(name=value) — временна промяна на настройка."""
    current = get_settings()

    def change(**values):
        for name, value in values.items():
            monkeypatch.setattr(current, name, value)
        return current

    return change


@pytest.fixture
def ai_on(settings, monkeypatch):
    """Включва 'настроен' AI с фалшив доставчик. Връща списък с извикванията; .reply(fn) сменя поведението."""
    settings(gemini_api_key="test-key-not-real")

    class Fake:
        def __init__(self):
            self.calls = []
            self.behaviour = lambda *_: fake_ai_json()

        def __call__(self, prompt, image, mime):
            self.calls.append({"prompt": prompt, "image": image, "mime": mime})
            return self.behaviour(prompt, image, mime)

    fake = Fake()
    monkeypatch.setattr(ai, "_call", fake)
    return fake


def stored_photo(scan_id) -> Path:
    """Криптираният файл на едно сканиране."""
    from app import photos

    with engine.connect() as con:
        name = con.execute(text("SELECT photo_file FROM scanned_items WHERE id=:i"), {"i": scan_id}).scalar_one()
    return photos.private_path(name)


class Account:
    def __init__(self, token: str, user_id: str, email: str):
        self.token, self.id, self.email = token, user_id, email
        self.headers = {"Authorization": f"Bearer {token}"}


@pytest.fixture
def make_user(client, outbox):
    def make(name: str = "Тест Потребител", city: str = "София", role: str = "user") -> Account:
        email = f"t{uuid.uuid4().hex[:16]}@example.com"
        r = client.post("/api/auth/register", json={"email": email, "password": PASSWORD, "display_name": name, "city": city})
        assert r.status_code == 201, r.text
        r = client.post("/api/auth/verify-register", json={"email": email, "code": last_code(outbox, email)})
        assert r.status_code == 200, r.text
        body = r.json()
        if role != "user":
            with engine.begin() as con:
                con.execute(text("UPDATE users SET role=:r WHERE id=:i"), {"r": role, "i": body["profile"]["user_id"]})
        return Account(body["access_token"], body["profile"]["user_id"], email)

    return make


def image_bytes(fmt: str = "JPEG", size=(320, 240), mode: str = "RGB", **save_args) -> bytes:
    colour = tuple(secrets.randbelow(256) for _ in range(len(mode)))  # различно съдържание = различен хеш
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, fmt, **save_args)
    return out.getvalue()


@pytest.fixture
def scan(client, ai_on):
    """Прави едно успешно сканиране за даден акаунт и връща JSON-а."""
    def make(account: Account, data: bytes | None = None, **headers):
        r = client.post("/api/scans/analyze", headers={**account.headers, **headers},
                        files={"file": ("a.jpg", data or image_bytes(), "image/jpeg")})
        assert r.status_code == 200, r.text
        return r.json()

    return make


def upcycle_id(scan_json: dict, n: int = 0) -> str:
    return [i for i in scan_json["ideas"] if i["kind"] == "upcycle"][n]["id"]
