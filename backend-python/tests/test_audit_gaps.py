"""Пропуски, открити при одита на целия код, и тестовете, които ги държат затворени."""
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import SecretStr
from sqlalchemy import event, text

import db_backup
from app import serve
from app.bootstrap import ensure_admin
from app.db import engine
from conftest import PASSWORD, ROOT, bidx, upcycle_id


@pytest.fixture
def public_post(client, make_user, scan):
    author, admin = make_user(), make_user(role="admin")
    post = client.post("/api/hub/posts", headers=author.headers, json={"ai_idea_id": upcycle_id(scan(author))}).json()
    client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": "approve"})
    return post["id"]


def comment(client, post, user, body):
    return client.post(f"/api/hub/posts/{post}/comments", headers=user.headers, json={"body": body})


def test_double_submitted_comment_is_stored_once(client, make_user, public_post):
    user = make_user()
    with ThreadPoolExecutor(6) as pool:
        replies = list(pool.map(lambda _: comment(client, public_post, user, "същото"), range(6)))
    assert {r.status_code for r in replies} == {201} and len({r.json()["id"] for r in replies}) == 1
    assert comment(client, public_post, user, "друго").json()["id"] != replies[0].json()["id"]
    with engine.begin() as con:
        assert con.execute(text("SELECT comments_count FROM hub_posts WHERE id=:p"), {"p": public_post}).scalar_one() == 2
        con.execute(text("UPDATE hub_comments SET created_at = created_at - interval '11 seconds'"))
    assert comment(client, public_post, user, "същото").json()["id"] != replies[0].json()["id"]  # по-късно е позволено


def test_comments_are_paginated_newest_first(client, make_user, public_post):
    user = make_user()
    for i in range(5):
        comment(client, public_post, user, f"к{i}")
    page = lambda n: client.get(f"/api/hub/posts/{public_post}/comments", headers=user.headers, params={"page": n, "limit": 2}).json()
    assert [c["body"] for c in page(1)["items"]] == ["к3", "к4"] and [c["body"] for c in page(3)["items"]] == ["к0"]
    assert (page(1)["total"], page(1)["pages"], page(1)["has_next"]) == (5, 3, True)
    assert client.get(f"/api/hub/posts/{public_post}/comments", headers=user.headers, params={"limit": 999}).json()["limit"] == 50


def queries(client, url, headers, limit):
    seen = []
    record = lambda *a: seen.append(1)
    event.listen(engine, "before_cursor_execute", record)
    try:
        assert client.get(url, headers=headers, params={"limit": limit}).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(seen)


def test_comments_and_applications_have_no_n_plus_one(client, make_user, public_post):
    admin = make_user(role="admin")
    for i in range(4):
        comment(client, public_post, make_user(), f"c{i}")
        client.post("/api/public/admin-request", json={"full_name": "Тест", "email": f"{uuid.uuid4().hex[:10]}@example.com",
                                                        "reason": "Причина за кандидатстване."})
    for url in (f"/api/hub/posts/{public_post}/comments", "/api/admin/applications"):
        assert queries(client, url, admin.headers, 1) == queries(client, url, admin.headers, 50) <= 5, url


def test_image_health_and_profile_routes_are_rate_limited(client, make_user, scan, settings):
    user = make_user()
    photo = scan(user)["photo_url"]
    settings(rate_media_per_min=2, rate_write_per_min=2)
    for call in (lambda: client.get("/health"),
                 lambda: client.get(f"/api/media/{uuid.uuid4()}"),
                 lambda: client.get(photo, headers=user.headers),
                 lambda: client.put("/api/profile", headers=user.headers, json={"bio": "x"})):
        from app.ratelimit import limiter

        limiter.reset()
        codes = [call().status_code for _ in range(3)]
        assert codes[2] == 429 and codes[0] != 429, codes


def test_cloud_server_command_has_every_local_hardening_option():
    command = (ROOT / "backend-python/Dockerfile").read_text(encoding="utf-8").split("CMD", 1)[1]
    options = serve.OPTIONS
    assert "--no-proxy-headers" in command and options["proxy_headers"] is False
    assert "--no-server-header" in command and options["server_header"] is False
    for flag, key in (("--ws", "ws"), ("--http", "http"), ("--limit-concurrency", "limit_concurrency"), ("--backlog", "backlog"),
                      ("--timeout-keep-alive", "timeout_keep_alive"), ("--timeout-graceful-shutdown", "timeout_graceful_shutdown"),
                      ("--h11-max-incomplete-event-size", "h11_max_incomplete_event_size")):
        assert f"{flag} {options[key]}" in command, flag


def test_backup_tool_keeps_tls_settings_for_cloud_databases():
    _, env, name = db_backup._connection("postgresql://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require")
    assert (env["PGSSLMODE"], env["PGCHANNELBINDING"], name) == ("require", "require", "db")


def test_squatting_the_admin_address_does_not_block_bootstrap(client, settings):
    target = f"owner{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/auth/register", json={"email": target, "password": PASSWORD, "display_name": "Чужд"})
    settings(admin_contact_email=target, admin_bootstrap_password=SecretStr("Bootstrap-pass-123"))
    with engine.begin() as con:
        admins = list(con.execute(text("SELECT id FROM users WHERE role='admin'")).scalars())
        con.execute(text("UPDATE users SET role='user' WHERE role='admin'"))
    try:
        ensure_admin()
        with engine.connect() as con:
            assert con.execute(text("SELECT role, email_verified FROM users WHERE email_blind_index=:i"), {"i": bidx(target)}).one() == ("admin", True)
    finally:
        with engine.begin() as con:
            con.execute(text("DELETE FROM users WHERE email_blind_index=:i"), {"i": bidx(target)})
            for admin_id in admins:
                con.execute(text("UPDATE users SET role='admin' WHERE id=:i"), {"i": admin_id})
