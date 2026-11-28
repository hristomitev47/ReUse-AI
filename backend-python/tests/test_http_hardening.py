"""Защитни заглавки, CORS/Host, ограничения на тялото, кеш, компресия и неизползвани протоколи."""
import asyncio

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import text
from starlette.websockets import WebSocketDisconnect

from app.cache import TTLCache
from app.db import engine
from app.main import app
from app.middleware import BodyLimitMiddleware


@pytest.mark.parametrize("url", ["/api/health", "/api/auth/me", "/api/admin/users", "/api/profile", "/api/nothing-here"])
def test_security_headers_on_every_api_response(client, url):
    h = client.get(url).headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert h["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert h["Cache-Control"] == "no-store"
    assert "Authorization" in h["Vary"]


def test_no_store_on_authenticated_payloads(client, make_user):
    admin = make_user(role="admin")
    for url in ("/api/profile", "/api/admin/dashboard", "/api/auth/me", "/api/admin/export/csv"):
        r = client.get(url, headers=admin.headers)
        assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"


def test_headers_also_on_rejections(client):
    r = client.post("/api/auth/login", content=b"x" * 400_000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and r.headers["X-Content-Type-Options"] == "nosniff"


def test_unhandled_errors_are_generic_and_keep_headers(client, make_user, monkeypatch):
    import app.routers.admin as admin_router

    def boom(_db):
        raise RuntimeError("secret internal path C:/x/y")

    monkeypatch.setattr(admin_router, "_build_dashboard", boom)
    r = client.get("/api/admin/dashboard", headers=make_user(role="admin").headers)
    assert r.status_code == 500 and "secret" not in r.text and r.headers["Cache-Control"] == "no-store"


def test_database_outage_is_503(client, make_user, monkeypatch):
    from sqlalchemy.exc import OperationalError

    import app.routers.admin as admin_router

    def down(_db):
        raise OperationalError("SELECT 1", {}, Exception("connection refused to 10.1.2.3"))

    monkeypatch.setattr(admin_router, "_build_dashboard", down)
    r = client.get("/api/admin/dashboard", headers=make_user(role="admin").headers)
    assert r.status_code == 503 and r.headers["Retry-After"] and "10.1.2.3" not in r.text


def test_foreign_host_header_rejected(client):
    assert client.get("/api/health", headers={"Host": "attacker.example"}).status_code == 400


@pytest.mark.parametrize("origin,allowed", [
    ("http://localhost:5173", True), ("null", True), ("file://", True),
    ("https://attacker.example", False), ("http://localhost:5173.attacker.example", False), ("nullx", False),
])
def test_cors_allow_list(client, origin, allowed):
    r = client.get("/api/health", headers={"Origin": origin})
    assert (r.headers.get("access-control-allow-origin") == origin) is allowed
    assert "access-control-allow-credentials" not in r.headers  # няма бисквитки -> няма CSRF


def test_oversized_json_rejected_also_when_chunked(client):
    def chunks():
        for _ in range(40):
            yield b" " * 10_000

    r = client.post("/api/auth/login", content=chunks(), headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_deeply_nested_json_is_not_a_500(client):
    payload = b"[" * 100_000 + b"]" * 100_000
    r = client.post("/api/auth/login", content=payload, headers={"Content-Type": "application/json"})
    assert r.status_code in (400, 422)


def run_body_limit(headers, messages, timeout=None, settings=None):
    sent, queue = [], list(messages)

    async def receive():
        if queue:
            return queue.pop(0)
        await asyncio.sleep(10)

    async def send(message):
        sent.append(message)

    async def inner(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    scope = {"type": "http", "path": "/api/auth/login", "method": "POST", "headers": headers}
    asyncio.run(BodyLimitMiddleware(inner)(scope, receive, send))
    return sent[0]["status"]


def test_content_length_with_transfer_encoding_rejected():
    assert run_body_limit([(b"content-length", b"4"), (b"transfer-encoding", b"chunked")], []) == 400
    assert run_body_limit([(b"content-length", b"-1")], []) == 400


def test_slow_body_times_out(settings):
    settings(body_read_timeout_seconds=0.2)
    assert run_body_limit([], [{"type": "http.request", "body": b"a", "more_body": True}]) == 408


def test_gzip_for_large_json(client, make_user):
    admin = make_user(role="admin")
    r = client.get("/api/admin/settings", headers={**admin.headers, "Accept-Encoding": "gzip"})
    assert r.headers["Content-Encoding"] == "gzip" and r.json()["cities"]


def test_dashboard_is_cached_and_invalidated_by_writes(client, make_user):
    admin = make_user(role="admin")
    get = lambda: client.get("/api/admin/dashboard", headers=admin.headers).json()["users"]
    before = get()
    with engine.begin() as con:  # запис покрай API-то -> кешът още пази старото
        con.execute(text("INSERT INTO users (email, password_hash) VALUES (gen_random_uuid()::text || '@x.com', 'x')"))
    assert get() == before
    make_user()  # запис през API-то -> инвалидиране
    assert get() == before + 2


def test_system_settings_cache_invalidated_on_save(client, make_user):
    admin = make_user(role="admin")
    get = lambda: client.get("/api/admin/settings", headers=admin.headers).json()["cities"]
    original = get()
    try:
        assert client.put("/api/admin/settings", headers=admin.headers, json={"cities": original + ["Тестград"]}).status_code == 200
        assert "Тестград" in get()
    finally:
        client.put("/api/admin/settings", headers=admin.headers, json={"cities": original})


def test_cache_does_not_store_values_computed_before_an_invalidation():
    box = TTLCache()

    def stale():
        box.invalidate("k")  # запис, докато се смята
        return "old"

    assert box.get_or_set("k", 60, stale) == "old"
    assert box.get_or_set("k", 60, lambda: "new") == "new"


# ---------------- неизползвани повърхности ----------------
@pytest.mark.parametrize("path", [
    "/graphql", "/api/graphql", "/saml/acs", "/api/auth/saml", "/oauth/authorize", "/api/auth/oauth/callback",
    "/api/auth/2fa", "/api/auth/otp", "/api/payments", "/api/checkout", "/api/subscriptions", "/ws",
])
def test_unused_protocol_endpoints_do_not_exist(client, path):
    assert client.get(path).status_code == 404
    assert client.post(path, json={"query": "{a:__typename b:__typename}"}).status_code == 404


def test_no_websocket_routes_and_handshake_refused(client):
    paths = set(app.openapi()["paths"])
    assert paths and all(p.startswith("/api/") for p in paths)
    assert not any(type(r).__name__ == "APIWebSocketRoute" for r in app.routes)
    for path in ("/ws", "/api/health", "/uploads/x"):
        with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(path):
            pass
        assert closed.value.code == 1008


def test_xml_request_bodies_are_not_parsed(client):
    xxe = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///c:/windows/win.ini">]><r>&x;</r>'
    r = client.post("/api/auth/login", content=xxe, headers={"Content-Type": "application/xml"})
    assert r.status_code == 422 and "[fonts]" not in r.text


def test_uploads_directory_cannot_be_traversed(client):
    for path in ("/uploads/../app/config.py", "/uploads/%2e%2e/.env", "/uploads/..%5c.env", "/uploads/"):
        assert client.get(path).status_code in (400, 404), path
