"""JWT, администраторски достъп, тайни, време за отговор при вход, граници на входните данни."""
import base64
import json
import statistics
import time
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest
from sqlalchemy import text

from app import security
from app.config import Settings, get_settings, validate_settings
from app.db import engine
from app.main import app
from conftest import PASSWORD, bidx

ADMIN_ROUTES = [
    ("GET", "/api/admin/dashboard"), ("GET", "/api/admin/users"), ("GET", "/api/admin/hub-posts"),
    ("GET", "/api/admin/scans"), ("GET", "/api/admin/settings"), ("PUT", "/api/admin/settings"),
    ("GET", "/api/admin/db-status"), ("GET", "/api/admin/export/csv"),
    ("PATCH", f"/api/admin/users/{uuid.uuid4()}"), ("PATCH", f"/api/admin/hub-posts/{uuid.uuid4()}"),
    ("GET", "/api/admin/applications"), ("PATCH", f"/api/admin/applications/{uuid.uuid4()}"),
    ("DELETE", f"/api/admin/applications/{uuid.uuid4()}"),
]
PUBLIC = {
    ("GET", "/health"), ("GET", "/api/media/{media_id}"),
    ("GET", "/api/health"), ("POST", "/api/auth/register"), ("POST", "/api/auth/login"),
    ("POST", "/api/auth/verify-register"), ("POST", "/api/auth/verify-login"), ("POST", "/api/auth/resend-code"),
    ("GET", "/api/auth/unsubscribe"), ("GET", "/api/public/stats"), ("GET", "/api/public/config"), ("POST", "/api/public/admin-request"),
    ("POST", "/api/public/unsubscribe-request"),
}


def all_routes():
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            yield method.upper(), path


def claims(account, **changes):
    now = datetime.now(timezone.utc)
    data = {"sub": account.id, "role": "user", "type": "access", "iat": now, "exp": now + timedelta(minutes=5)}
    data.update(changes)
    return {k: v for k, v in data.items() if v is not None}


def signed(payload, key=None, algorithm="HS256"):
    return jwt.encode(payload, key or get_settings().jwt_secret, algorithm=algorithm)


def me(client, token):
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code


def b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


# ---------------- JWT ----------------
def test_valid_token_accepted_and_has_required_claims(client, make_user):
    user = make_user()
    assert me(client, user.token) == 200
    payload = jwt.decode(user.token, options={"verify_signature": False})
    assert {"sub", "role", "exp", "iat", "type"} <= payload.keys() and payload["type"] == "access"
    assert jwt.get_unverified_header(user.token)["alg"] == "HS256"


@pytest.mark.parametrize("alg", ["none", "None", "NONE", "nOnE"])
def test_alg_none_rejected(client, make_user, alg):
    user = make_user(role="admin")
    exp = int(time.time()) + 300
    token = f"{b64({'alg': alg, 'typ': 'JWT'})}.{b64({'sub': user.id, 'role': 'admin', 'type': 'access', 'iat': exp - 300, 'exp': exp})}."
    assert me(client, token) == 401
    assert client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_other_hmac_algorithm_rejected(client, make_user):
    user = make_user()
    assert me(client, signed(claims(user), algorithm="HS512")) == 401


def test_wrong_signature_and_tampered_payload_rejected(client, make_user):
    user = make_user()
    assert me(client, signed(claims(user), key="another-secret-" + uuid.uuid4().hex * 2)) == 401
    header, _, signature = user.token.split(".")
    forged = jwt.decode(user.token, options={"verify_signature": False}) | {"role": "admin"}
    token = f"{header}.{b64(forged)}.{signature}"
    assert client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"}).status_code == 401


@pytest.mark.parametrize("missing", ["sub", "role", "exp", "iat", "type"])
def test_every_claim_is_required(client, make_user, missing):
    user = make_user()
    assert me(client, signed(claims(user, **{missing: None}))) == 401


@pytest.mark.parametrize("changes", [
    {"type": "refresh"}, {"type": 1}, {"role": "superuser"}, {"sub": "not-a-uuid"},
    {"exp": datetime.now(timezone.utc) - timedelta(seconds=5)},
])
def test_bad_claim_values_rejected(client, make_user, changes):
    assert me(client, signed(claims(make_user(), **changes))) == 401


@pytest.mark.parametrize("token", ["", "abc", "a.b.c", "x" * 5000])
def test_garbage_tokens_rejected_without_500(client, token):
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_role_is_read_from_database_not_token(client, make_user):
    user = make_user()
    token = signed(claims(user, role="admin"))  # дори с валиден подпис
    assert client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"}).status_code == 403


@pytest.mark.parametrize("status,expected", [("suspended", 403), ("deleted", 401)])
def test_blocked_accounts_lose_access_immediately(client, make_user, status, expected):
    user = make_user()
    with engine.begin() as con:
        con.execute(text("UPDATE users SET status=:s WHERE id=:i"), {"s": status, "i": user.id})
    assert me(client, user.token) == expected


# ---------------- достъп ----------------
@pytest.mark.parametrize("method,path", ADMIN_ROUTES)
def test_admin_routes_block_anonymous_users_and_moderators(client, make_user, method, path):
    assert client.request(method, path, json={}).status_code == 401
    for role in ("user", "moderator"):
        assert client.request(method, path, json={}, headers=make_user(role=role).headers).status_code == 403


def test_admin_route_list_is_complete():
    declared = {(m, p.replace("{user_id}", "{}").replace("{post_id}", "{}").replace("{application_id}", "{}")) for m, p in all_routes() if p.startswith("/api/admin/")}
    tested = {(m, "/".join("{}" if len(s) == 36 else s for s in p.split("/"))) for m, p in ADMIN_ROUTES}
    assert declared == tested


def test_every_non_public_route_requires_authentication(client):
    checked = 0
    for method, path in all_routes():
        if (method, path) in PUBLIC:
            continue
        url = path.replace("{user_id}", str(uuid.uuid4())).replace("{post_id}", str(uuid.uuid4())).replace("{application_id}", str(uuid.uuid4()))
        status = client.request(method, url).status_code
        assert status == 401, f"{method} {path} -> {status}"
        checked += 1
    assert checked >= 20


def test_admin_can_use_admin_routes(client, make_user):
    admin = make_user(role="admin")
    assert client.get("/api/admin/dashboard", headers=admin.headers).status_code == 200


# ---------------- тайни ----------------
@pytest.mark.parametrize("secret", [
    "", "short", "a" * 64, "ab" * 32, "смени-ме-с-дълъг-случаен-низ-1234567890", "change-me-0123456789abcdefghijklmnop",
])
@pytest.mark.parametrize("env", ["development", "production"])
def test_weak_jwt_secrets_refused_in_every_mode(secret, env):
    with pytest.raises(RuntimeError):
        validate_settings(Settings(jwt_secret=secret, app_env=env, database_url="postgresql+psycopg://u:strong@h/db"))


def test_production_refuses_default_database_password_and_wildcards():
    good = get_settings().jwt_secret
    with pytest.raises(RuntimeError):
        validate_settings(Settings(jwt_secret=good, app_env="production",
                                   database_url="postgresql+psycopg://reuse_ai:reuse_ai_pass@127.0.0.1/reuse_ai"))
    for bad in ({"cors_origins": "*"}, {"allowed_hosts": "*"}):
        with pytest.raises(RuntimeError):
            validate_settings(Settings(jwt_secret=good, **bad))
    prod = dict(jwt_secret=good, app_env="production", database_url="postgresql+psycopg://u:S7rong@h/db")
    for bad in ({"smtp_password": ""}, {"smtp_password": "x", "skip_admin_email_code": True}):
        with pytest.raises(RuntimeError):
            validate_settings(Settings(**prod, **bad))
    validate_settings(Settings(**prod, smtp_password="not-a-real-password", skip_admin_email_code=False))


def test_default_rate_limits_are_strict():
    defaults = {n: f.default for n, f in Settings.model_fields.items()}
    assert defaults["rate_login_per_min"] <= 10 and defaults["rate_register_per_10min"] <= 5
    assert defaults["rate_scan_per_min"] <= 10 and defaults["rate_post_per_min"] <= 10
    assert defaults["max_user_scans_per_day"] == 15 and defaults["max_upload_mb"] == 5
    assert defaults["ai_timeout_seconds"] == 25


# ---------------- време за отговор при вход ----------------
def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_unknown_email_still_runs_bcrypt_with_same_cost(client, monkeypatch):
    seen = []
    real = bcrypt.checkpw

    def spy(password, hashed):
        seen.append(hashed)
        return real(password, hashed)

    monkeypatch.setattr(security.bcrypt, "checkpw", spy)
    r = login(client, f"nobody-{uuid.uuid4().hex}@example.com", PASSWORD)
    assert r.status_code == 401
    assert len(seen) == 1 and seen[0].startswith(b"$2b$12$")


def test_login_timing_does_not_reveal_registered_emails(client, make_user):
    user = make_user()
    unknown_email = f"nobody-{uuid.uuid4().hex}@example.com"
    known, unknown = [], []
    for _ in range(7):  # редуваме, за да не влияе дрейфът на машината
        for email, bucket in ((user.email, known), (unknown_email, unknown)):
            start = time.perf_counter()
            r = login(client, email, "wrong-password-1")
            bucket.append(time.perf_counter() - start)
            assert r.status_code == 401 and r.json() == {"detail": "Грешен имейл или парола."}
    ratio = statistics.median(unknown) / statistics.median(known)
    print(f"\n    login timing: known={statistics.median(known) * 1000:.0f} ms unknown={statistics.median(unknown) * 1000:.0f} ms ratio={ratio:.2f}")
    assert 0.7 < ratio < 1.4


def test_repeated_failures_lock_the_email_for_known_and_unknown_alike(client, make_user, settings):
    settings(rate_login_failures_per_15min=3)
    for email in (make_user().email, f"ghost-{uuid.uuid4().hex}@example.com"):
        codes = [login(client, email, "wrong-password-1").status_code for _ in range(4)]
        assert codes == [401, 401, 401, 429]
        blocked = login(client, email, PASSWORD)
        assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0


# ---------------- граници на входните данни ----------------
def register(client, **changes):
    body = {"email": f"b{uuid.uuid4().hex[:12]}@example.com", "password": PASSWORD, "display_name": "Иван"} | changes
    return client.post("/api/auth/register", json=body)


@pytest.mark.parametrize("name,status", [("ab", 201), ("я" * 52, 201), ("я" * 53, 422), ("a" * 5000, 422), ("a", 422), ("   a   ", 422)])
def test_display_name_bounds(client, name, status):
    assert register(client, display_name=name).status_code == status


def test_display_name_bounds_on_profile_update(client, make_user):
    user = make_user()
    assert client.put("/api/profile", headers=user.headers, json={"display_name": "x" * 52}).status_code == 200
    assert client.put("/api/profile", headers=user.headers, json={"display_name": "x" * 53}).status_code == 422


def test_control_null_and_bidi_characters_are_stripped(client):
    r = register(client, display_name="Ив\x00ан\x07 ‮Петров\n")
    assert r.status_code == 201
    with engine.connect() as con:
        name = con.execute(text("SELECT p.display_name FROM profiles p JOIN users u ON u.id = p.user_id WHERE u.email_blind_index = :e"),
                           {"e": bidx(r.json()["email"])}).scalar_one()
    assert name == "Иван Петров"


def test_name_made_only_of_control_characters_is_rejected(client):
    assert register(client, display_name="\x00\x00\x00\x00").status_code == 422


def test_email_longer_than_254_rejected(client):
    long_email = "a" * 64 + "@" + ".".join(["b" * 60] * 4) + ".com"
    assert len(long_email) > 254 and register(client, email=long_email).status_code == 422


def test_password_with_nul_or_too_long_rejected_without_500(client):
    assert register(client, password="abc12345\x00").status_code == 422
    assert register(client, password="п1" * 40).status_code == 422  # > 72 байта


@pytest.mark.parametrize("extra", ["role", "__proto__", "constructor", "prototype", "status", "is_verified"])
def test_unknown_and_prototype_keys_rejected(client, extra):
    assert register(client, **{extra: "admin"}).status_code == 422


def test_profile_update_cannot_escalate(client, make_user):
    user = make_user()
    for body in ({"role": "admin"}, {"eco_level": 10}, {"user_id": str(uuid.uuid4())}):
        assert client.put("/api/profile", headers=user.headers, json=body).status_code == 422


def test_null_for_required_column_is_ignored_not_500(client, make_user):
    user = make_user("Старо Име")
    r = client.put("/api/profile", headers=user.headers, json={"display_name": None, "city": None, "tools": None})
    assert r.status_code == 200 and r.json()["display_name"] == "Старо Име"


def test_validation_errors_do_not_echo_the_password(client):
    r = register(client, password="SuperSecretValue", display_name="a")
    assert r.status_code == 422 and "SuperSecretValue" not in r.text


@pytest.mark.parametrize("q", ["'; DROP TABLE users; --", "%00", "a\x00b", "%%%%%%%%%%%%%%%%", "\\", "_" * 500])
def test_hostile_search_terms_are_harmless(client, make_user, q):
    user = make_user()
    admin = make_user(role="admin")
    assert client.get("/api/hub/posts", params={"q": q}, headers=user.headers).status_code == 200
    assert client.get("/api/admin/users", params={"q": q}, headers=admin.headers).status_code == 200


def test_percent_in_search_is_literal(client, make_user):
    admin = make_user(role="admin")
    assert client.get("/api/admin/users", params={"q": "%"}, headers=admin.headers).json()["total"] == 0


def test_system_settings_reject_unexpected_structure(client, make_user):
    admin = make_user(role="admin")
    for payload in (
        {"__proto__": {"polluted": True}},
        {"item_categories": [{"id": "x", "name": "X", "__proto__": 1}]},
        {"safety_rules": [{"id": "x", "text": "t", "enabled": "yes"}]},
        {"cities": [{"constructor": "x"}]},
        {"cities": ["x" * 81]},
    ):
        assert client.put("/api/admin/settings", headers=admin.headers, json=payload).status_code == 422, payload
