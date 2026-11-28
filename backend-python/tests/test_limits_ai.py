"""Ограничения на заявките (429), тавани за AI разход, таймаути и грешки на AI доставчика."""
import threading
import time
import uuid
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import text

from app import ai
from app.db import engine
from app.ratelimit import SlidingWindowLimiter, client_ip, limiter
from conftest import PASSWORD, REAL_AI_CALL, UPLOAD_DIR, fake_ai_json, image_bytes, upcycle_id


def analyze(client, account, data=None, **headers):
    return client.post("/api/scans/analyze", headers={**account.headers, **headers},
                       files={"file": ("a.jpg", data or image_bytes(), "image/jpeg")})


def usage_rows():
    with engine.connect() as con:
        return [r[0] for r in con.execute(text("SELECT status FROM ai_usage_logs ORDER BY id"))]


def assert_429(response):
    assert response.status_code == 429, response.text
    assert int(response.headers["Retry-After"]) >= 1


# ---------------- ограничения на заявките ----------------
def test_login_rate_limit_per_ip(client, settings):
    settings(rate_login_per_min=3)
    send = lambda: client.post("/api/auth/login", json={"email": f"{uuid.uuid4().hex}@example.com", "password": "x1"})
    assert [send().status_code for _ in range(3)] == [401, 401, 401]
    assert_429(send())


def test_register_rate_limit(client, settings):
    settings(rate_register_per_10min=2)
    send = lambda: client.post("/api/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com", "password": PASSWORD, "display_name": "Ваня"})
    assert [send().status_code for _ in range(2)] == [201, 201]
    assert_429(send())


def test_hub_post_rate_limit_is_per_user(client, make_user, scan, settings):
    a, b = make_user(), make_user()
    mine, theirs = scan(a), scan(b)
    settings(rate_post_per_min=2)
    send = lambda who, s, n: client.post("/api/hub/posts", headers=who.headers, json={"ai_idea_id": upcycle_id(s, n)})
    assert [send(a, mine, 0).status_code, send(a, mine, 1).status_code] == [201, 201]
    assert_429(send(a, mine, 2))
    assert send(b, theirs, 0).status_code == 201  # друг потребител от същия IP не е засегнат


def test_hub_feed_rate_limit(client, make_user, settings):
    user = make_user()
    settings(rate_feed_per_min=2)
    assert [client.get("/api/hub/posts", headers=user.headers).status_code for _ in range(2)] == [200, 200]
    assert_429(client.get("/api/hub/posts", headers=user.headers))


def test_analyze_rate_limit(client, make_user, ai_on, settings):
    user = make_user()
    settings(rate_scan_per_min=2)
    assert [analyze(client, user).status_code for _ in range(2)] == [200, 200]
    assert_429(analyze(client, user))
    assert len(ai_on.calls) == 2


def test_forwarded_headers_cannot_evade_the_limit(client, settings):
    settings(rate_login_per_min=3)
    codes = [
        client.post("/api/auth/login", json={"email": f"{uuid.uuid4().hex}@example.com", "password": "x1"},
                    headers={"X-Forwarded-For": f"10.9.{i}.1", "X-Real-IP": f"10.8.{i}.1"}).status_code
        for i in range(5)
    ]
    assert codes == [401, 401, 401, 429, 429]


@pytest.mark.parametrize("trusted,peer,forwarded,expected", [
    ("", "203.0.113.9", "1.2.3.4", "203.0.113.9"),
    ("127.0.0.1", "203.0.113.9", "1.2.3.4", "203.0.113.9"),          # непознат клиент не се слуша
    ("127.0.0.1", "127.0.0.1", "1.2.3.4", "1.2.3.4"),
    ("127.0.0.1", "127.0.0.1", "6.6.6.6, 1.2.3.4", "1.2.3.4"),       # лявата (подправяема) част се игнорира
    ("10.0.0.0/8", "10.0.0.2", "1.2.3.4, 10.0.0.7", "1.2.3.4"),
    ("127.0.0.1", "127.0.0.1", "garbage", "127.0.0.1"),
])
def test_client_ip_trusted_proxy_rules(settings, trusted, peer, forwarded, expected):
    settings(trusted_proxies=trusted)
    request = SimpleNamespace(client=SimpleNamespace(host=peer), headers={"x-forwarded-for": forwarded})
    assert client_ip(request) == expected


def test_limiter_window_slides_and_memory_is_bounded(monkeypatch):
    import app.ratelimit as module

    now = [1000.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    box = SlidingWindowLimiter()
    assert box.acquire("b", "k", 2, 60) is None and box.acquire("b", "k", 2, 60) is None
    assert box.acquire("b", "k", 2, 60) == 60
    now[0] += 61
    assert box.acquire("b", "k", 2, 60) is None
    monkeypatch.setattr(module, "_MAX_KEYS", 50)
    for i in range(500):
        box.acquire("b", f"spoofed{i}", 2, 60)
    assert len(box._hits) <= 50


# ---------------- тавани за AI ----------------
def test_user_daily_cap(client, make_user, ai_on, settings):
    settings(max_user_scans_per_day=2)
    a, b = make_user(), make_user()
    assert [analyze(client, a).status_code for _ in range(2)] == [200, 200]
    r = analyze(client, a)
    assert_429(r)
    assert "дневния си лимит" in r.json()["detail"]
    assert analyze(client, b).status_code == 200
    assert len(ai_on.calls) == 3  # отказаната заявка не е стигнала до доставчика


def test_global_daily_cap(client, make_user, ai_on, settings):
    settings(max_global_ai_calls_per_day=2)
    codes = [analyze(client, make_user()).status_code for _ in range(3)]
    assert codes == [200, 200, 429] and len(ai_on.calls) == 2


def test_monthly_spend_cap(client, make_user, ai_on, settings):
    settings(max_monthly_ai_spend_eur=0.05, ai_cost_per_call_eur=0.02)
    user = make_user()
    codes = [analyze(client, user).status_code for _ in range(3)]
    assert codes == [200, 200, 429] and len(ai_on.calls) == 2


def test_zero_cap_is_a_kill_switch(client, make_user, ai_on, settings):
    settings(max_global_ai_calls_per_day=0)
    assert_429(analyze(client, make_user()))
    assert ai_on.calls == []


def test_parallel_requests_cannot_overshoot_the_cap(client, make_user, ai_on, settings):
    settings(max_global_ai_calls_per_day=3)
    ai_on.behaviour = lambda *_: (time.sleep(0.3), fake_ai_json())[1]
    users = [make_user() for _ in range(8)]
    codes = []
    threads = [threading.Thread(target=lambda u=u: codes.append(analyze(client, u).status_code)) for u in users]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(codes) == [200] * 3 + [429] * 5
    assert len(ai_on.calls) == 3


def test_failed_calls_still_count_against_the_cap(client, make_user, ai_on, settings):
    settings(max_user_scans_per_day=1)
    ai_on.behaviour = lambda *_: "not json"
    user = make_user()
    assert analyze(client, user).status_code == 502
    assert_429(analyze(client, user))
    assert usage_rows() == ["failed"]


def test_dashboard_shows_usage_against_caps(client, make_user, ai_on):
    admin, user = make_user(role="admin"), make_user()
    before = client.get("/api/admin/dashboard", headers=admin.headers).json()["ai_usage"]
    assert before["calls_today"] == 0
    assert analyze(client, user).status_code == 200
    after = client.get("/api/admin/dashboard", headers=admin.headers).json()["ai_usage"]  # кешът е инвалидиран
    assert after["calls_today"] == 1 and after["est_spend_month_eur"] == 0.01
    assert after["max_calls_per_day"] == 200 and after["max_monthly_spend_eur"] == 10 and after["max_user_scans_per_day"] == 15


# ---------------- таймаути и грешки ----------------
def raising(error):
    def behaviour(*_):
        raise error

    return behaviour


@pytest.mark.parametrize("behaviour,status", [
    (raising(httpx.ReadTimeout("read timed out")), 504),
    (raising(httpx.ConnectTimeout("connect timed out")), 504),
    (raising(httpx.ConnectError("secret-internal-host refused")), 502),
    (raising(KeyError("candidates")), 502),
    (raising(ValueError("secret-internal-detail")), 502),
    (lambda *_: "<html>rate limited</html>", 502),
    (lambda *_: "{broken", 502),
    (lambda *_: fake_ai_json(repairability=99), 502),
])
def test_ai_errors_are_mapped_without_leaking_internals(client, make_user, ai_on, behaviour, status):
    ai_on.behaviour = behaviour
    before = set(UPLOAD_DIR.iterdir())
    r = analyze(client, make_user())
    assert r.status_code == status, r.text
    for leak in ("Traceback", "secret-internal", "httpx", "candidates", "test-key-not-real"):
        assert leak not in r.text
    assert set(UPLOAD_DIR.iterdir()) == before  # нищо не се записва при провал


def test_hanging_provider_is_cut_off_at_the_deadline(client, make_user, ai_on, settings):
    settings(ai_timeout_seconds=0.5)
    ai_on.behaviour = lambda *_: (time.sleep(3), fake_ai_json())[1]
    start = time.perf_counter()
    r = analyze(client, make_user())
    assert r.status_code == 504 and time.perf_counter() - start < 2.5


def test_retry_after_a_timeout_works(client, make_user, ai_on):
    user, photo = make_user(), image_bytes()
    ai_on.behaviour = raising(httpx.ReadTimeout("t"))
    assert analyze(client, user, photo, **{"Idempotency-Key": "retry-key-0001"}).status_code == 504
    ai_on.behaviour = lambda *_: fake_ai_json()
    assert analyze(client, user, photo, **{"Idempotency-Key": "retry-key-0001"}).status_code == 200


@pytest.mark.parametrize("provider", ["anthropic", "openai"])
def test_rest_provider_client_uses_timeouts_and_keeps_key_out_of_url(settings, monkeypatch, provider):
    s = settings(ai_provider=provider, ai_timeout_seconds=25, **{f"{provider}_api_key": "test-key-not-real"})
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), timeout=request.extensions["timeout"])
        raise httpx.ReadTimeout("slow", request=request)

    real_client = httpx.Client
    monkeypatch.setattr(ai.httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(ai, "_call", REAL_AI_CALL)
    with pytest.raises(ai.AITimeout):
        ai.analyze_image(b"x", "image/jpeg", [], "София", "")
    assert seen["timeout"] == {"connect": 5.0, "read": 25, "write": 25, "pool": 25}
    assert s.ai_key not in seen["url"]


def fake_gemini(monkeypatch, outcome):
    """Истинският google-genai клиент с подменен HTTP транспорт — нищо не излиза в мрежата."""
    from google import genai

    seen = {}

    def handler(request):
        seen.update(url=str(request.url), headers=dict(request.headers), body=request.content.decode(), calls=seen.get("calls", 0) + 1)
        return outcome(request)

    real = genai.Client

    def build(api_key, http_options):
        seen.update(timeout_ms=http_options.timeout)
        http_options.httpx_client = httpx.Client(transport=httpx.MockTransport(handler))
        return real(api_key=api_key, http_options=http_options)

    monkeypatch.setattr(ai.genai, "Client", build)
    monkeypatch.setattr(ai, "_call", REAL_AI_CALL)
    return seen


def test_gemini_uses_the_sdk_with_model_image_and_json(settings, monkeypatch):
    settings(ai_provider="gemini", ai_model="gemini-3.8-flash", gemini_api_key="test-key-not-real")
    reply = {"candidates": [{"content": {"role": "model", "parts": [{"text": fake_ai_json()}]}}]}
    seen = fake_gemini(monkeypatch, lambda _: httpx.Response(200, json=reply))
    result = ai.analyze_image(b"x", "image/jpeg", [], "София", "", ["Предупреждавай за остри ръбове"])
    assert result.title == "Тестов стол"
    assert "gemini-3.8-flash:generateContent" in seen["url"] and "test-key-not-real" not in seen["url"]
    assert seen["headers"]["x-goog-api-key"] == "test-key-not-real" and seen["timeout_ms"] == 25000
    assert "image/jpeg" in seen["body"] and "application/json" in seen["body"]


@pytest.mark.parametrize("outcome,error", [
    ("timeout", ai.AITimeout), (500, ai.AIFailure), (429, ai.AIFailure), (400, ai.AIFailure),
])
def test_gemini_errors_are_mapped_and_not_retried(settings, monkeypatch, outcome, error):
    settings(ai_provider="gemini", gemini_api_key="test-key-not-real")

    def respond(request):
        if outcome == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(outcome, json={"error": {"code": outcome, "message": "secret-internal"}})

    seen = fake_gemini(monkeypatch, respond)
    with pytest.raises(error) as caught:
        ai.analyze_image(b"x", "image/jpeg", [], "София", "")
    assert "secret-internal" not in str(caught.value) and seen["calls"] == 1


def test_ai_text_is_cleaned_and_truncated(client, make_user, ai_on):
    ai_on.behaviour = lambda *_: fake_ai_json(title="Стол\x00" + "x" * 500, materials=["м\x00" * 100] * 40,
                                              summary="<script>alert(1)</script>")
    body = analyze(client, make_user()).json()
    assert len(body["title"]) == 120 and "\x00" not in body["title"]
    assert len(body["materials"]) == 15 and all(len(m) <= 60 for m in body["materials"])
    assert body["ai_summary"] == "<script>alert(1)</script>"  # пази се като текст; React/Compose го показват буквално


def test_user_values_are_not_re_expanded_inside_the_prompt():
    prompt = ai.build_prompt(["{guidance}", "{city}"], "{tools}", "ТАЕН-СПРАВОЧНИК")
    assert prompt.count("ТАЕН-СПРАВОЧНИК") == 1 and "{guidance}, {city}" in prompt


def test_rate_limit_state_is_reset_between_tests():
    assert limiter._hits == {}
