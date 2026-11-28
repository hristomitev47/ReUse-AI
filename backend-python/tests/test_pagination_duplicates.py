"""Пагинация и защита от двойни действия."""
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import event, text

from app.db import engine
from conftest import PASSWORD, fake_ai_json, image_bytes, upcycle_id

PAGE_KEYS = {"items", "total", "page", "limit", "pages", "has_next"}


def analyze(client, account, data, **headers):
    return client.post("/api/scans/analyze", headers={**account.headers, **headers}, files={"file": ("a.jpg", data, "image/jpeg")})


def count(sql, **params):
    with engine.connect() as con:
        return con.execute(text(sql), params).scalar_one()


@pytest.fixture
def populated(client, make_user, scan, settings):
    """3 сканирания и 3 одобрени публикации на един потребител."""
    user, admin = make_user(), make_user(role="admin")
    scans = [scan(user) for _ in range(3)]
    for s in scans:
        post = client.post("/api/hub/posts", headers=user.headers, json={"ai_idea_id": upcycle_id(s)}).json()
        client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": "approve"})
    return user, admin


ENDPOINTS = ["/api/hub/posts", "/api/scans/my", "/api/admin/users", "/api/admin/hub-posts", "/api/admin/scans"]


@pytest.mark.parametrize("url", ENDPOINTS)
def test_pagination_metadata_and_page_walk(client, populated, url):
    user, admin = populated
    headers = (admin if "admin" in url else user).headers
    first = client.get(url, params={"limit": 2}, headers=headers).json()
    assert set(first) == PAGE_KEYS and len(first["items"]) == 2 and first["page"] == 1 and first["has_next"] is True
    assert first["total"] >= 3 and first["pages"] == (first["total"] + 1) // 2

    seen = []
    for page in range(1, first["pages"] + 1):
        body = client.get(url, params={"limit": 2, "page": page}, headers=headers).json()
        seen += [item.get("id") or item.get("user_id") for item in body["items"]]
        assert body["has_next"] is (page < first["pages"])
    assert len(seen) == len(set(seen)) == first["total"]  # без дубли и пропуски

    beyond = client.get(url, params={"page": first["pages"] + 5, "limit": 2}, headers=headers).json()
    assert beyond["items"] == [] and beyond["has_next"] is False


@pytest.mark.parametrize("url", ENDPOINTS)
@pytest.mark.parametrize("params,limit,page", [
    ({"limit": 1000}, 50, 1), ({"limit": 0}, 1, 1), ({"limit": -5, "page": -3}, 1, 1),
    ({"page": 10**30}, 20, 1_000_000), ({}, 20, 1),
])
def test_limit_is_capped_at_50(client, make_user, url, params, limit, page):
    headers = make_user(role="admin").headers
    r = client.get(url, params=params, headers=headers)
    assert r.status_code == 200
    assert (r.json()["limit"], r.json()["page"]) == (limit, page)


def count_queries(client, url, headers, **params):
    statements = []

    def record(conn, cursor, statement, *_):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        assert client.get(url, params=params, headers=headers).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(statements)


@pytest.mark.parametrize("url", ENDPOINTS)
def test_no_n_plus_one_queries(client, populated, url):
    user, admin = populated
    headers = (admin if "admin" in url else user).headers
    one, many = count_queries(client, url, headers, limit=1), count_queries(client, url, headers, limit=50)
    assert many == one and many <= 5, f"{url}: {one} -> {many}"


def test_dashboard_kpis_use_few_queries(client, populated):
    _, admin = populated
    from app.cache import cache

    cache.clear()
    # 1 за потребителя + KPI + категории + градове + AI разход
    assert count_queries(client, "/api/admin/dashboard", admin.headers) <= 5
    assert count_queries(client, "/api/admin/dashboard", admin.headers) <= 1  # от кеша


# ---------------- дубликати ----------------
def test_duplicate_post_returns_409_not_500(client, make_user, scan):
    user = make_user()
    body = {"ai_idea_id": upcycle_id(scan(user))}
    assert client.post("/api/hub/posts", headers=user.headers, json=body).status_code == 201
    assert client.post("/api/hub/posts", headers=user.headers, json=body).status_code == 409


def test_parallel_double_publish_creates_one_post(client, make_user, scan):
    user = make_user()
    body = {"ai_idea_id": upcycle_id(scan(user))}
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: client.post("/api/hub/posts", headers=user.headers, json=body).status_code, range(6)))
    assert sorted(codes) == [201] + [409] * 5
    assert count("SELECT count(*) FROM hub_posts WHERE author_id=:u", u=user.id) == 1


def test_idempotency_key_replays_the_same_post(client, make_user, scan):
    user = make_user()
    body = {"ai_idea_id": upcycle_id(scan(user)), "caption": "веднъж"}
    headers = {**user.headers, "Idempotency-Key": uuid.uuid4().hex}
    first = client.post("/api/hub/posts", headers=headers, json=body)
    second = client.post("/api/hub/posts", headers=headers, json=body)
    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json()["id"] == second.json()["id"] and second.headers["Idempotent-Replayed"] == "true"


def test_idempotency_key_reuse_with_other_body_is_422(client, make_user, scan):
    user = make_user()
    s = scan(user)
    headers = {**user.headers, "Idempotency-Key": "same-key-123456"}
    assert client.post("/api/hub/posts", headers=headers, json={"ai_idea_id": upcycle_id(s, 0)}).status_code == 201
    assert client.post("/api/hub/posts", headers=headers, json={"ai_idea_id": upcycle_id(s, 1)}).status_code == 422


@pytest.mark.parametrize("key", ["short", "has spaces here", "x" * 129, "auto:forged-key"])
def test_malformed_idempotency_key_rejected(client, make_user, key):
    r = client.post("/api/hub/posts", headers={**make_user().headers, "Idempotency-Key": key}, json={"ai_idea_id": str(uuid.uuid4())})
    assert r.status_code == 422


def test_idempotency_keys_are_scoped_per_user(client, make_user, ai_on):
    key = {"Idempotency-Key": "shared-key-abcdef"}
    a, b = make_user(), make_user()
    ra, rb = analyze(client, a, image_bytes(), **key), analyze(client, b, image_bytes(), **key)
    assert ra.status_code == rb.status_code == 200 and ra.json()["id"] != rb.json()["id"]


def test_same_key_analyze_is_charged_once(client, make_user, ai_on):
    user, photo = make_user(), image_bytes()
    key = {"Idempotency-Key": uuid.uuid4().hex}
    first, second = analyze(client, user, photo, **key), analyze(client, user, photo, **key)
    assert first.json()["id"] == second.json()["id"] and second.headers["Idempotent-Replayed"] == "true"
    assert len(ai_on.calls) == 1
    assert count("SELECT count(*) FROM scanned_items WHERE user_id=:u", u=user.id) == 1


def test_same_photo_without_key_is_deduplicated_briefly(client, make_user, ai_on):
    user, photo = make_user(), image_bytes()
    first, second = analyze(client, user, photo), analyze(client, user, photo)
    assert first.json()["id"] == second.json()["id"] and len(ai_on.calls) == 1
    with engine.begin() as con:  # след прозореца същата снимка се анализира отново
        con.execute(text("UPDATE idempotency_keys SET created_at = now() - interval '31 seconds'"))
    third = analyze(client, user, photo)
    assert third.json()["id"] != first.json()["id"] and len(ai_on.calls) == 2


def test_double_submit_while_in_flight_gets_409(client, make_user, ai_on):
    release = threading.Event()
    ai_on.behaviour = lambda *_: (release.wait(10), fake_ai_json())[1]
    user, photo, results = make_user(), image_bytes(), []
    first = threading.Thread(target=lambda: results.append(analyze(client, user, photo).status_code))
    first.start()
    deadline = time.time() + 10
    while not ai_on.calls and time.time() < deadline:
        time.sleep(0.02)
    second = analyze(client, user, photo)
    release.set()
    first.join(20)
    assert second.status_code == 409 and second.headers["Retry-After"] and results == [200]
    assert len(ai_on.calls) == 1


# ---------------- харесвания ----------------
@pytest.fixture
def public_post(client, make_user, scan):
    author, admin = make_user(), make_user(role="admin")
    post = client.post("/api/hub/posts", headers=author.headers, json={"ai_idea_id": upcycle_id(scan(author))}).json()
    client.patch(f"/api/admin/hub-posts/{post['id']}", headers=admin.headers, json={"action": "approve"})
    return post["id"]


def test_like_toggles(client, make_user, public_post):
    user = make_user()
    like = lambda: client.post(f"/api/hub/posts/{public_post}/like", headers=user.headers).json()
    assert [like(), like(), like()] == [{"liked": True, "likes_count": 1}, {"liked": False, "likes_count": 0}, {"liked": True, "likes_count": 1}]


def test_concurrent_likes_never_500_and_count_stays_correct(client, make_user, public_post):
    users = [make_user() for _ in range(5)]
    jobs = [u for u in users for _ in range(5)]  # всеки натиска 5 пъти едновременно
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda u: client.post(f"/api/hub/posts/{public_post}/like", headers=u.headers).status_code, jobs))
    assert set(codes) == {200}
    rows = count("SELECT count(*) FROM hub_post_likes WHERE post_id=:p", p=public_post)
    assert rows == 5  # нечетен брой натискания на човек
    assert count("SELECT likes_count FROM hub_posts WHERE id=:p", p=public_post) == rows


def test_parallel_registration_with_same_email(client):
    body = {"email": f"{uuid.uuid4().hex}@example.com", "password": PASSWORD, "display_name": "Двойник"}
    variants = [body, {**body, "email": body["email"].upper()}] * 3
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda b: client.post("/api/auth/register", json=b).status_code, variants))
    assert sorted(codes) == [201] + [409] * 5


@pytest.mark.parametrize("text_length,status", [(500, 201), (501, 422)])
def test_comment_and_caption_limits(client, make_user, scan, public_post, text_length, status):
    user = make_user()
    r = client.post(f"/api/hub/posts/{public_post}/comments", headers=user.headers, json={"body": "я" * text_length})
    assert r.status_code == status
    r = client.post("/api/hub/posts", headers=user.headers, json={"ai_idea_id": upcycle_id(scan(user)), "caption": "я" * text_length})
    assert r.status_code == status
