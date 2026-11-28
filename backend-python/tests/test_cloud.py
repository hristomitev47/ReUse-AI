"""Облачен режим: снимки в SQL, /health, Neon адреси, администратор, имейли през HTTPS."""
import uuid

import httpx
import conftest
import db_target
import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app import crypto, email_service
from app.bootstrap import ensure_admin
from app.config import Settings, get_settings
from app.db import engine
from conftest import PASSWORD, REAL_DISPATCH, UPLOAD_DIR, bidx, image_bytes, upcycle_id


def one(sql, **params):
    with engine.connect() as con:
        return con.execute(text(sql), params).one()


def test_health_checks_the_database(client, monkeypatch):
    from sqlalchemy.exc import OperationalError

    import app.main as main

    assert client.get("/health").json() == {"status": "ok", "database": "ok"}

    class Down:
        def connect(self):
            raise OperationalError("SELECT 1", {}, Exception("neon asleep at 10.0.0.1"))

    monkeypatch.setattr(main, "engine", Down())
    r = client.get("/health")
    assert r.status_code == 503 and "10.0.0.1" not in r.text


@pytest.mark.parametrize("given", ["postgres://u:p@ep-x.neon.tech/db?sslmode=require",
                                   "postgresql://u:p@ep-x.neon.tech/db?sslmode=require"])
def test_cloud_database_urls_are_accepted_with_ssl_kept(given):
    url = Settings(database_url=given).database_url
    assert url.startswith("postgresql+psycopg://") and url.endswith("sslmode=require")


def test_dead_pooled_connections_are_replaced(client):
    assert engine.pool._pre_ping is True
    with engine.connect() as con:
        pid = con.execute(text("SELECT pg_backend_pid()")).scalar_one()
    with engine.connect() as other:  # "заспалата" база прекъсва връзките
        other.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"))
    assert client.get("/health").status_code == 200 and pid


def test_render_hostname_is_allowed_automatically():
    assert "reuse-ai-api.onrender.com" in Settings(render_external_hostname="reuse-ai-api.onrender.com").allowed_hosts_list


def test_db_storage_keeps_images_in_sql_encrypted(client, make_user, scan, settings):
    settings(storage_mode="db")
    owner, stranger, admin = make_user(), make_user(), make_user(role="admin")
    files_before = set(UPLOAD_DIR.rglob("*"))
    result = scan(owner)
    reference = one("SELECT photo_file FROM scanned_items WHERE id=:i", i=result["id"])[0]
    assert reference.startswith("db:") and set(UPLOAD_DIR.rglob("*")) == files_before  # нищо на диска
    raw = one("SELECT data FROM media_blobs WHERE id=:i", i=reference[3:])[0]
    assert bytes(raw).startswith(b"RAIF1") and b"JFIF" not in bytes(raw)

    url = f"/api/scans/{result['id']}/image"
    assert result["photo_url"] == url
    assert client.get(url, headers=owner.headers).content.startswith(b"\xff\xd8\xff")
    assert client.get(url, headers=admin.headers).status_code == 200
    assert client.get(url, headers=stranger.headers).status_code == 404
    assert client.get(f"/api/media/{reference[3:]}").status_code == 404  # частното не се издава

    post = client.post("/api/hub/posts", headers=owner.headers, json={"ai_idea_id": upcycle_id(result)}).json()
    act = lambda a: client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": a})
    assert act("approve").status_code == 200
    public = one("SELECT public_photo_url FROM scanned_items WHERE id=:i", i=result["id"])[0]
    assert public.startswith("/api/media/")
    served = client.get(public)
    assert served.status_code == 200 and served.content.startswith(b"\xff\xd8\xff")
    act("remove")
    assert client.get(public).status_code == 404
    act("restore")

    assert client.request("DELETE", "/api/profile/me", headers=owner.headers, json={"password": PASSWORD}).status_code == 200
    assert one("SELECT count(*) FROM media_blobs WHERE user_id=:u", u=owner.id) == (0,)


def test_seeded_admin_uses_the_sender_address(client):
    assert one("SELECT role FROM users WHERE email_blind_index=:i", i=bidx("reuseai.project@gmail.com")) == ("admin",)


def test_legacy_admin_email_is_renamed_keeping_the_password(client):
    new = bidx("reuseai.project@gmail.com")
    row = one("SELECT id, password_hash FROM users WHERE email_blind_index=:i", i=new)
    with engine.begin() as con:  # база отпреди смяната
        con.execute(text("UPDATE users SET email_blind_index=:i, email_encrypted=:e WHERE id=:u"),
                    {"i": bidx("admin@reuseai.bg"), "e": crypto.encrypt_text("admin@reuseai.bg", "users.email_encrypted"), "u": row[0]})
    ensure_admin()
    ensure_admin()
    assert one("SELECT id, password_hash FROM users WHERE email_blind_index=:i", i=new) == row


def test_admin_bootstrap_only_when_there_is_no_admin(client, settings):
    target = f"boss{uuid.uuid4().hex[:8]}@example.com"
    settings(admin_contact_email=target, admin_bootstrap_password=SecretStr("Bootstrap-pass-123"))
    ensure_admin()  # вече има админ -> нищо
    assert one("SELECT count(*) FROM users WHERE email_blind_index=:i", i=bidx(target)) == (0,)
    with engine.begin() as con:
        admins = [r[0] for r in con.execute(text("SELECT id FROM users WHERE role='admin'"))]
        con.execute(text("UPDATE users SET role='user' WHERE role='admin'"))
    try:
        settings(admin_bootstrap_password=SecretStr("short"))
        ensure_admin()
        assert one("SELECT count(*) FROM users WHERE role='admin'") == (0,)
        settings(admin_bootstrap_password=SecretStr("Bootstrap-pass-123"))
        ensure_admin()
        assert one("SELECT role, email_verified FROM users WHERE email_blind_index=:i", i=bidx(target)) == ("admin", True)
    finally:
        with engine.begin() as con:
            con.execute(text("DELETE FROM users WHERE email_blind_index=:i"), {"i": bidx(target)})
            for admin_id in admins:
                con.execute(text("UPDATE users SET role='admin' WHERE id=:i"), {"i": admin_id})


def test_brevo_https_email_path(monkeypatch, settings):
    settings(brevo_api_key=SecretStr("test-brevo-key"))
    seen = {}

    def post(url, json, headers, timeout):
        seen.update(url=url, json=json, headers=headers)
        return httpx.Response(201, request=httpx.Request("POST", url))

    monkeypatch.setattr(email_service.httpx, "post", post)
    monkeypatch.setattr(email_service, "_smtp_send", lambda _: pytest.fail("SMTP не бива да се ползва"))
    assert REAL_DISPATCH(email_service.code_mail("a@real-domain.test", "login", "123456")) is True
    assert seen["url"] == "https://api.brevo.com/v3/smtp/email" and seen["headers"] == {"api-key": "test-brevo-key"}
    assert seen["json"]["sender"]["email"] == "reuseai.project@gmail.com" and "123456" in seen["json"]["textContent"]
    assert get_settings().admin_contact_email == "reuseai.project@gmail.com"


@pytest.mark.parametrize("url, local", [
    ("postgresql+psycopg://u:p@127.0.0.1:5432/db", True),
    ("postgresql://u:p@localhost/db", True),
    ("postgresql://u:p@ep-cool-name.eu-central-1.aws.neon.tech/db?sslmode=require&channel_binding=require", False),
    ("postgresql+psycopg://u:p@ep-cool-name-pooler.eu-central-1.aws.neon.tech/db", False),
    ("postgres://u:p@10.1.2.3:5432/db", False),
])
def test_cloud_database_is_recognised_and_never_used_by_tests(url, local):
    assert db_target.is_local(url) is local
    assert conftest.pick_database(url) == (url if local else conftest.LOCAL_DATABASE_URL)


def test_launcher_skips_local_postgres_for_cloud_database():
    bat = (conftest.ROOT / "scripts/start-backend.bat").read_text(encoding="utf-8")
    check = bat.index("db_target.py")
    assert check < bat.index("call :portable_pg") and "if errorlevel 10 goto db_init" in bat
    assert bat.index("\n:db_init") < bat.index("-m app.init_db")


def test_android_launchers_use_the_real_adb_folder_and_the_right_address():
    scripts = conftest.ROOT / "scripts"
    with_adb = [p for p in scripts.glob("*.bat") if "adb.exe" in p.read_text(encoding="utf-8")]
    assert {p.name for p in with_adb} >= {"start-emulator.bat", "start-phone.bat"}
    for script in with_adb:
        assert "\\platform-tools\\adb.exe" in script.read_text(encoding="utf-8"), script.name
    phone = (scripts / "start-phone.bat").read_bytes()
    assert phone.count(b"\r\n") == phone.count(b"\n"), "cmd.exe needs CRLF"
    assert b"reverse tcp:8000 tcp:8000" in phone and b"http://127.0.0.1:8000/" in phone and b"10.0.2.2" not in phone
    network = (conftest.ROOT / "mobile-android/app/src/debug/res/xml/network_security_config.xml").read_text(encoding="utf-8")
    assert ">127.0.0.1<" in network and ">localhost<" in network
