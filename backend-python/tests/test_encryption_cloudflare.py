"""Криптиране в покой, частни снимки, Turnstile, Cloudflare заглавки, HSTS, CORS, миграция."""
import base64
import uuid
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app import crypto, turnstile
from app.config import Settings, get_settings, validate_settings
from app.db import engine
from app.init_db import init_db
from app.ratelimit import client_ip
from conftest import PASSWORD, UPLOAD_DIR, bidx, image_bytes, last_code, stored_photo, upcycle_id


def one(sql, **params):
    with engine.connect() as con:
        return con.execute(text(sql), params).one()


# ---------------------------------------------------------------- AES-256-GCM
def test_roundtrip_format_and_unique_nonces():
    a, b = crypto.encrypt_text("тайна@пример.бг", "ctx"), crypto.encrypt_text("тайна@пример.бг", "ctx")
    assert a.startswith("enc:v1:") and a != b and "тайна" not in a
    nonce, body = a.split(":")[2:]
    assert len(base64.b64decode(nonce)) == 12 and len(base64.b64decode(body)) == len("тайна@пример.бг".encode()) + 16
    assert crypto.decrypt_text(a, "ctx") == "тайна@пример.бг"


def flip(part: str) -> str:
    raw = bytearray(base64.b64decode(part))
    raw[0] ^= 1
    return base64.b64encode(raw).decode()


def test_tampering_is_detected():
    good = crypto.encrypt_text("secret value", "users.x")
    _, _, nonce, body = good.split(":")
    for bad in (f"enc:v1:{flip(nonce)}:{body}", f"enc:v1:{nonce}:{flip(body)}", f"enc:v1:{nonce}:{body[:-8]}",
                "enc:v1:abc", "plain text", good.replace("enc:v1", "enc:v2")):
        with pytest.raises(crypto.CryptoError):
            crypto.decrypt_text(bad, "users.x")
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt_text(good, "profiles.bio_encrypted")  # преместен в друга колона
    blob = bytearray(crypto.encrypt_file(b"photo", "a.jpg.enc"))
    blob[-1] ^= 1
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt_file(bytes(blob), "a.jpg.enc")


def test_wrong_or_missing_key_fails_closed(settings):
    stored = crypto.encrypt_text("x", "c")
    settings(data_encryption_key=SecretStr(base64.urlsafe_b64encode(bytes(range(32))).decode()))
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt_text(stored, "c")
    for bad in ("", "short", base64.urlsafe_b64encode(b"a" * 32).decode()):
        settings(data_encryption_key=SecretStr(bad), blind_index_key=SecretStr(bad))
        with pytest.raises(crypto.CryptoError):
            crypto.encrypt_text("x", "c")
        with pytest.raises(crypto.CryptoError):
            crypto.blind_index("a@b.bg")


def test_no_key_has_a_default_in_code():
    for name in ("data_encryption_key", "blind_index_key", "backup_encryption_key", "turnstile_secret_key"):
        assert Settings.model_fields[name].default.get_secret_value() == ""


# ---------------------------------------------------------------- SQL
def test_sql_never_holds_plaintext_pii_but_lookup_works(client, make_user, outbox):
    user = make_user()
    client.put("/api/profile", headers=user.headers, json={"bio": "УникалнаБиография"})
    applicant = f"app{uuid.uuid4().hex[:10]}@example.com"
    client.post("/api/public/admin-request", json={"full_name": "Тест", "email": applicant,
                "reason": "УникалнаПричинаЗаМен", "experience": "УникаленОпит"})
    with engine.connect() as con:
        everything = " ".join(
            str(row) for table in ("users", "profiles", "admin_applications", "email_verification_codes")
            for row in con.execute(text(f"SELECT t::text FROM {table} t")))
        columns = set(con.execute(text("SELECT table_name || '.' || column_name FROM information_schema.columns "
                                       "WHERE table_schema='public'")).scalars())
    for secret in (user.email, applicant, "reuseai.project@gmail.com", "milena.dimitrova@example.bg",
                   "УникалнаБиография", "УникалнаПричинаЗаМен", "УникаленОпит"):
        assert secret not in everything, secret
    assert not columns & {"users.email", "profiles.bio", "admin_applications.email", "admin_applications.reason",
                          "admin_applications.experience", "email_verification_codes.email"}
    assert one("SELECT email_encrypted LIKE 'enc:v1:%', length(email_blind_index) FROM users WHERE id=:i", i=user.id) == (True, 64)

    # вход и уникалност по blind index, без значение от главни букви
    r = client.post("/api/auth/register", json={"email": user.email.upper(), "password": PASSWORD, "display_name": "Двойник"})
    assert r.status_code == 409
    assert client.post("/api/auth/login", json={"email": user.email.upper(), "password": PASSWORD}).status_code == 200
    assert client.get("/api/profile", headers=user.headers).json()["bio"] == "УникалнаБиография"
    admin = make_user(role="admin")
    found = client.get("/api/admin/users", params={"q": user.email}, headers=admin.headers).json()
    assert found["total"] == 1 and found["items"][0]["email"] == user.email
    apps = client.get("/api/admin/applications", headers=admin.headers).json()["items"]
    assert any(a["email"] == applicant and a["reason"] == "УникалнаПричинаЗаМен" for a in apps)
    assert user.email in client.get("/api/admin/export/csv", headers=admin.headers).text


def test_blind_index_is_keyed():
    import hashlib

    assert bidx("A@B.bg ") == bidx("a@b.bg") != hashlib.sha256(b"a@b.bg").hexdigest()


def test_plaintext_rows_from_an_older_database_are_migrated_idempotently(client):
    user_id, email = uuid.uuid4(), f"old{uuid.uuid4().hex[:8]}@example.com"
    with engine.begin() as con:  # както изглежда база отпреди криптирането
        con.execute(text("ALTER TABLE users ADD COLUMN email TEXT"))
        con.execute(text("ALTER TABLE profiles ADD COLUMN bio TEXT"))
        con.execute(text("INSERT INTO users (id, email, password_hash) VALUES (:i, :e, 'x')"), {"i": user_id, "e": email.upper()})
        con.execute(text("INSERT INTO profiles (user_id, display_name, bio) VALUES (:i, 'Стар', 'старо био')"), {"i": user_id})
    init_db()
    init_db()
    row = one("SELECT u.email_encrypted, u.email_blind_index, p.bio_encrypted FROM users u JOIN profiles p ON p.user_id=u.id WHERE u.id=:i", i=user_id)
    assert crypto.decrypt_text(row[0], "users.email_encrypted") == email and row[1] == bidx(email)
    assert crypto.decrypt_text(row[2], "profiles.bio_encrypted") == "старо био"
    assert one("SELECT count(*) FROM information_schema.columns WHERE table_name IN ('users','profiles') AND column_name IN ('email','bio')") == (0,)
    with engine.begin() as con:
        con.execute(text("DELETE FROM users WHERE id=:i"), {"i": user_id})


# ---------------------------------------------------------------- снимки
def test_private_photo_is_encrypted_on_disk_and_served_only_to_owner_or_admin(client, make_user, scan):
    owner, stranger, admin = make_user(), make_user(), make_user(role="admin")
    result = scan(owner)
    path = stored_photo(result["id"])
    raw = path.read_bytes()
    assert path.parent.name == "private" and raw.startswith(b"RAIF1") and b"JFIF" not in raw
    url = result["photo_url"]
    assert url == f"/api/scans/{result['id']}/image"
    for who in (owner, admin):
        r = client.get(url, headers=who.headers)
        assert r.status_code == 200 and r.content.startswith(b"\xff\xd8\xff") and r.headers["Content-Type"] == "image/jpeg"
    assert client.get(url).status_code == 401 and client.get(url, headers=stranger.headers).status_code == 404
    for direct in (f"/uploads/private/{path.name}", f"/uploads/PRIVATE/{path.name}", f"/uploads/private%5c{path.name}"):
        assert client.get(direct).status_code == 404, direct

    path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    broken = client.get(url, headers=owner.headers)
    assert broken.status_code == 500 and b"RAIF1" not in broken.content


def test_public_copy_exists_only_while_the_post_is_approved(client, make_user, scan):
    author, viewer, admin = make_user(), make_user(), make_user(role="admin")
    result = scan(author)
    post = client.post("/api/hub/posts", headers=author.headers, json={"ai_idea_id": upcycle_id(result)}).json()
    assert post["photo_url"].startswith("/api/scans/")  # чакаща: още нищо публично
    act = lambda a: client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": a})
    act("approve")
    card = next(p for p in client.get("/api/hub/posts", headers=viewer.headers, params={"limit": 50}).json()["items"] if p["id"] == post["id"])
    assert card["photo_url"].startswith("/uploads/")
    public = client.get(card["photo_url"])
    assert public.status_code == 200 and public.content.startswith(b"\xff\xd8\xff")
    act("remove")
    assert client.get(card["photo_url"]).status_code == 404 and not (UPLOAD_DIR / card["photo_url"].split("/")[-1]).exists()


# ---------------------------------------------------------------- Turnstile
def application(client, token=None):
    body = {"full_name": "Тест Кандидат", "email": f"t{uuid.uuid4().hex[:10]}@example.com", "reason": "Искам да помагам тук."}
    if token is not None:
        body["turnstile_token"] = token
    return client.post("/api/public/admin-request", json=body)


@pytest.fixture
def cloudflare(monkeypatch, settings):
    settings(turnstile_secret_key=SecretStr("test-secret"))
    seen = []

    def post(url, data, timeout):
        seen.append((url, data))
        return httpx.Response(200, json={"success": data["response"] == "good-token"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(turnstile.httpx, "post", post)
    return seen


def test_turnstile_rejects_missing_and_invalid_tokens(client, cloudflare, outbox):
    before = len(outbox)
    assert application(client).status_code == 403 and application(client, "bad-token").status_code == 403
    assert len(outbox) == before
    assert application(client, "good-token").status_code == 201
    url, data = cloudflare[-1]
    assert url == "https://challenges.cloudflare.com/turnstile/v0/siteverify"
    assert data["secret"] == "test-secret" and data["remoteip"]


def test_turnstile_outage_fails_closed(client, cloudflare, monkeypatch):
    def down(*_a, **_k):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(turnstile.httpx, "post", down)
    assert application(client, "good-token").status_code == 503


def test_turnstile_blank_secret_is_dev_only(client, settings):
    assert application(client).status_code == 201
    settings(app_env="production")
    assert application(client).status_code == 503


# ---------------------------------------------------------------- Cloudflare
def request(peer, **headers):
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=headers)


@pytest.mark.parametrize("trust,peer,header,expected", [
    (False, "127.0.0.1", "203.0.113.5", "127.0.0.1"),
    (True, "127.0.0.1", "203.0.113.5", "203.0.113.5"),
    (True, "::1", "2001:db8::1", "2001:db8::1"),
    (True, "198.51.100.7", "203.0.113.5", "198.51.100.7"),  # директен клиент не може да подправи
    (True, "127.0.0.1", "garbage", "127.0.0.1"),
])
def test_cf_connecting_ip_only_when_trusted(settings, trust, peer, header, expected):
    settings(trust_cloudflare_headers=trust)
    assert client_ip(request(peer, **{"cf-connecting-ip": header})) == expected


def test_hsts_only_for_https(client, settings, monkeypatch):
    from app import middleware

    assert "Strict-Transport-Security" not in client.get("/api/health", headers={"X-Forwarded-Proto": "https"}).headers
    settings(trust_cloudflare_headers=True)
    monkeypatch.setattr(middleware, "from_local_proxy", lambda _peer: True)
    assert "max-age=31536000" in client.get("/api/health", headers={"X-Forwarded-Proto": "https"}).headers["Strict-Transport-Security"]
    assert "Strict-Transport-Security" not in client.get("/api/health").headers
    assert client.get("https://testserver/api/health").headers["Strict-Transport-Security"]


@pytest.mark.parametrize("origin,allowed", [
    ("https://reuse.me.workers.dev", True), ("https://abc.reuse.pages.dev", True), ("null", True),
    ("http://reuse.me.workers.dev", False), ("https://workers.dev", False), ("https://evil-workers.dev", False),
    ("https://x.pages.dev.attacker.example", False), ("https://attacker.example", False),
])
def test_cors_patterns(origin, allowed):
    import re

    s = Settings(cors_origin_patterns="https://*.workers.dev,https://*.pages.dev")
    assert bool(re.fullmatch(s.cors_regex, origin)) is allowed


@pytest.mark.parametrize("pattern", ["*", "https://*", "https://*.dev*", "http://*.pages.dev", "https://a*.pages.dev"])
def test_overbroad_cors_patterns_refused(pattern):
    with pytest.raises(RuntimeError):
        validate_settings(Settings(jwt_secret=get_settings().jwt_secret, cors_origin_patterns=pattern))


def test_untrusted_proxy_is_reported_once(settings, caplog):
    from app import ratelimit

    ratelimit._warned_proxies.clear()
    settings(trust_cloudflare_headers=True, trusted_proxies="10.0.0.0/8")
    assert client_ip(request("10.2.3.4", **{"cf-connecting-ip": "203.0.113.5"})) == "203.0.113.5"  # проксито на Render
    assert "TRUSTED_PROXIES" not in caplog.text
    for _ in range(3):
        assert client_ip(request("100.64.0.7", **{"cf-connecting-ip": "203.0.113.5"})) == "100.64.0.7"
    assert caplog.text.count("100.64.0.7") == 1
    ratelimit._warned_proxies.clear()
