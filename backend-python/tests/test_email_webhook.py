"""HTTPS имейл уебхук: Python подписва, а истинският google-apps-script-email.js (в Node) проверява и "изпраща"."""
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import time

import httpx
import pytest
from pydantic import SecretStr

from app import email_service
from app.config import Settings, validate_settings
from conftest import REAL_DISPATCH, ROOT

SECRET = secrets.token_urlsafe(40)
SCRIPT = ROOT / "scripts/google-apps-script-email.js"


@pytest.fixture
def apps_script(settings):
    """start(secret=..., quota=...) -> функция, връщаща "изпратените" писма."""
    processes = []

    def start(script_secret=SECRET, quota=100, client_secret=SECRET):
        process = subprocess.Popen(
            [shutil.which("node"), str(ROOT / "backend-python/tests/webhook_harness.js"), str(SCRIPT)],
            stdout=subprocess.PIPE, text=True, env=dict(os.environ, WEBHOOK_SECRET=script_secret, QUOTA=str(quota)))
        processes.append(process)
        base = f"http://127.0.0.1:{int(process.stdout.readline())}"
        settings(email_webhook_url=base + "/exec", email_webhook_secret=SecretStr(client_secret), smtp_password=SecretStr(""))
        return lambda: httpx.get(base + "/sent").json()

    yield start
    for process in processes:
        process.kill()
        process.wait()


def mail(**changes):
    fields = dict(to="person@real-domain.test", subject="ReUse AI: код за вход", text="Код: 123456 ✓", html="<p>Здравей 123456</p>",
                  kind="login", dev_code="123456")
    return email_service.Mail(**{**fields, **changes})


def test_signed_request_sends_mail_with_cyrillic_intact(apps_script, caplog):
    sent = apps_script()
    caplog.set_level("DEBUG")
    assert REAL_DISPATCH(mail(reply_to="candidate@real-domain.test")) is True
    assert sent() == [{"to": "person@real-domain.test", "subject": "ReUse AI: код за вход", "body": "Код: 123456 ✓",
                       "htmlBody": "<p>Здравей 123456</p>", "name": "ReUse AI", "replyTo": "candidate@real-domain.test"}]
    assert SECRET not in caplog.text


@pytest.mark.parametrize("script, quota, error", [
    ("x" * 40, 100, "bad-signature"), ("", 100, "not-configured"), (SECRET, 0, "quota"),
])
def test_script_refusals_are_reported_and_nothing_is_sent(apps_script, caplog, script, quota, error):
    sent = apps_script(script_secret=script, quota=quota)
    assert REAL_DISPATCH(mail()) is False
    assert sent() == [] and error in caplog.text and SECRET not in caplog.text


def signed(data: dict, secret: str = SECRET) -> dict:
    payload = json.dumps(data)
    return {"payload": payload, "signature": hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()}


def post(url: str, body) -> dict:
    return httpx.get(httpx.post(url, json=body).headers["location"]).json()


def test_replayed_stale_tampered_and_multi_recipient_requests_are_refused(apps_script, settings):
    sent = apps_script()
    url = settings().email_webhook_url
    message = {"action": "send", "to": "a@real-domain.test", "subject": "s", "text": "t", "html": "h", "ts": int(time.time()), "nonce": "n1"}
    body = signed(message)
    assert post(url, body) == {"ok": True}
    assert post(url, body) == {"ok": False, "error": "replay"}
    assert post(url, signed({**message, "nonce": "n2", "ts": int(time.time()) - 600}))["error"] == "stale"
    changed = dict(signed({**message, "nonce": "n3"}))
    changed["payload"] = changed["payload"].replace("a@real-domain.test", "evil@real-domain.test")
    assert post(url, changed)["error"] == "bad-signature"
    for i, to in enumerate(["a@x.test,b@x.test", "a@x.test b@x.test", "Name <a@x.test>", "nobody"]):
        assert post(url, signed({**message, "nonce": f"r{i}", "to": to}))["error"] == "bad-recipient", to
    assert post(url, "garbage")["ok"] is False
    assert len(sent()) == 1


def test_ping_checks_the_secret_without_sending(apps_script):
    sent = apps_script(quota=42)
    assert email_service.webhook_request({"action": "ping"}) == {"ok": True, "remaining": 42}
    assert sent() == []


def test_failing_webhook_falls_back_to_brevo(settings, monkeypatch, caplog):
    settings(email_webhook_url="https://script.google.com/macros/s/x/exec", email_webhook_secret=SecretStr(SECRET),
             brevo_api_key=SecretStr("k"), smtp_password=SecretStr(""))
    calls = []

    def fake_post(url, json, timeout, headers=None):
        calls.append(url)
        status = 201 if "brevo" in url else 500
        return httpx.Response(status, request=httpx.Request("POST", url))

    monkeypatch.setattr(email_service.httpx, "post", fake_post)
    assert REAL_DISPATCH(mail()) is True
    assert [u.split("/")[2] for u in calls] == ["script.google.com", "api.brevo.com"]
    assert "webhook" in caplog.text


@pytest.mark.parametrize("location, error", [
    ("https://accounts.google.com/ServiceLogin?x=1", "login-page"),
    ("http://script.googleusercontent.com/echo", "login-page"),
    ("https://script.googleusercontent.com.attacker.test/echo", "login-page"),
])
def test_redirects_leave_only_to_google(settings, monkeypatch, location, error):
    settings(email_webhook_url="https://script.google.com/macros/s/x/exec", email_webhook_secret=SecretStr(SECRET))
    monkeypatch.setattr(email_service.httpx, "post", lambda url, **_: httpx.Response(302, headers={"location": location}, request=httpx.Request("POST", url)))
    monkeypatch.setattr(email_service.httpx, "get", lambda *a, **k: pytest.fail("не бива да следваме този адрес"))
    with pytest.raises(email_service.WebhookError, match=error):
        email_service.webhook_request({"action": "ping"})


def production(**changes) -> Settings:
    base = dict(app_env="production", jwt_secret=secrets.token_urlsafe(48), smtp_password=SecretStr(""), brevo_api_key=SecretStr(""),
                database_url="postgresql://u:strong@db.example.test/app", skip_admin_email_code=False,
                email_webhook_url="https://script.google.com/macros/s/x/exec", email_webhook_secret=SecretStr(SECRET))
    return Settings(**{**base, **changes})


def test_production_accepts_the_webhook_as_the_only_mail_path():
    validate_settings(production())


@pytest.mark.parametrize("changes", [
    {"email_webhook_url": "http://script.google.com/macros/s/x/exec"},
    {"email_webhook_url": "http://127.0.0.1:9/exec"},  # локален http само в development
    {"email_webhook_url": "script.google.com/x"},
    {"email_webhook_secret": SecretStr("short")},
    {"email_webhook_url": ""},  # нито един път за имейли
])
def test_unsafe_webhook_settings_stop_the_start(changes):
    with pytest.raises(RuntimeError):
        validate_settings(production(**changes))


def test_script_holds_no_secret():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "getProperty('WEBHOOK_SECRET')" in source and "computeHmacSha256Signature(text, secret, Utilities.Charset.UTF_8)" in source


def test_startup_log_names_the_mail_paths_and_warns_about_smtp_on_render(settings):
    password = "abcdefghijklmnop"
    settings(smtp_password=SecretStr(password), smtp_host="smtp.gmail.com", render_external_hostname="x.onrender.com")
    text = " ".join(email_service.startup_report())
    assert "smtp" in text and "EMAIL_WEBHOOK_URL" in text and password not in text
    settings(email_webhook_url="https://script.google.com/macros/s/x/exec", email_webhook_secret=SecretStr(SECRET))
    text = " ".join(email_service.startup_report())
    assert "webhook -> smtp" in text and "Render" not in text and SECRET not in text and "script.google.com" not in text
