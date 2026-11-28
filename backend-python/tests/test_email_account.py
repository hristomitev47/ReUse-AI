"""Кодове по имейл, SMTP, отписване, изтриване на профил, публични крайни точки."""
import hashlib
import smtplib
import ssl
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app import email_service, unsubscribe
from app.db import engine
from app.init_db import init_db
from conftest import PASSWORD, REAL_DISPATCH, bidx, last_code, stored_photo, upcycle_id

PROJECT_EMAIL = "reuseai.project@gmail.com"


def rows(sql, **params):
    with engine.connect() as con:
        return con.execute(text(sql), params).all()


def run(sql, **params):
    with engine.begin() as con:
        con.execute(text(sql), params)


def count(table, user_id, column="user_id"):
    return rows(f"SELECT count(*) FROM {table} WHERE {column} = :u", u=user_id)[0][0]  # имената са константи от теста


def codes_of(email, columns):
    return rows(f"SELECT {columns} FROM email_verification_codes c JOIN users u ON u.id=c.user_id "
                "WHERE u.email_blind_index=:e", e=bidx(email))


def new_email():
    return f"e{uuid.uuid4().hex[:16]}@example.com"


def register(client, email=None, **extra):
    email = email or new_email()
    r = client.post("/api/auth/register", json={"email": email, "password": PASSWORD, "display_name": "Код Тест"} | extra)
    return email, r


def verify(client, purpose, email, code):
    return client.post(f"/api/auth/verify-{purpose}", json={"email": email, "code": code})


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


def age_codes(seconds=61):
    run(f"UPDATE email_verification_codes SET created_at = created_at - interval '{int(seconds)} seconds'")


# ---------------------------------------------------------------- регистрация и вход
def test_register_issues_no_token_until_the_code_is_verified(client, outbox):
    email, r = register(client)
    assert r.status_code == 201
    assert r.json() == {"requires_verification": True, "email": email, "resend_after_seconds": 60}
    assert [m.kind for m in outbox] == ["register"] and outbox[0].to == email
    code = last_code(outbox, email)
    assert len(code) == 6 and code.isdigit() and code in outbox[0].text and code in outbox[0].html
    assert code not in r.text and rows("SELECT email_verified FROM users WHERE email_blind_index=:e", e=bidx(email))[0][0] is False

    done = verify(client, "register", email, code)
    assert done.status_code == 200 and done.json()["access_token"]
    assert done.json()["profile"]["email_verified"] is True
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {done.json()['access_token']}"}).status_code == 200


def test_only_an_hmac_of_the_code_is_stored(client, outbox):
    email, _ = register(client)
    code = last_code(outbox, email)
    stored = codes_of(email, "code_hash, attempts_left, used_at")
    assert len(stored) == 1 and stored[0][1] == 5 and stored[0][2] is None
    digest = stored[0][0]
    assert len(digest) == 64 and code not in digest
    assert digest != hashlib.sha256(code.encode()).hexdigest()  # без тайния ключ не се налучква офлайн


def test_code_is_single_use(client, outbox):
    email, _ = register(client)
    code = last_code(outbox, email)
    assert verify(client, "register", email, code).status_code == 200
    assert verify(client, "register", email, code).status_code == 400  # replay
    assert codes_of(email, "used_at")[0][0] is not None


def test_five_wrong_attempts_kill_the_code(client, outbox):
    email, _ = register(client)
    code = last_code(outbox, email)
    for _ in range(5):
        assert verify(client, "register", email, wrong(code)).status_code == 400
    assert verify(client, "register", email, code).status_code == 400
    assert codes_of(email, "attempts_left")[0][0] == 0


def test_parallel_guessing_cannot_exceed_five_attempts(client, outbox):
    email, _ = register(client)
    code = last_code(outbox, email)
    guesses = [f"{(int(code) + i) % 1_000_000:06d}" for i in range(1, 21)]
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(lambda g: verify(client, "register", email, g).status_code, guesses)) == {400}
    assert codes_of(email, "attempts_left")[0][0] == 0
    assert verify(client, "register", email, code).status_code == 400


def test_parallel_redeem_gives_one_token(client, outbox):
    email, _ = register(client)
    code = last_code(outbox, email)
    with ThreadPoolExecutor(6) as pool:
        statuses = list(pool.map(lambda _: verify(client, "register", email, code).status_code, range(6)))
    assert sorted(statuses) == [200] + [400] * 5


def test_expired_code_rejected(client, outbox):
    email, _ = register(client)
    run("UPDATE email_verification_codes SET expires_at = now() - interval '1 second' "
        "WHERE user_id IN (SELECT id FROM users WHERE email_blind_index=:e)", e=bidx(email))
    assert verify(client, "register", email, last_code(outbox, email)).status_code == 400


def test_code_is_bound_to_purpose_and_user(client, make_user, outbox):
    email, _ = register(client)
    code = last_code(outbox, email)
    assert verify(client, "login", email, code).status_code == 400
    assert verify(client, "register", make_user().email, code).status_code == 400
    assert verify(client, "register", f"nobody-{new_email()}", code).status_code == 400


@pytest.mark.parametrize("bad", ["12345", "1234567", "abcdef", "12 456", "１２３４５６"])
def test_malformed_codes_rejected(client, bad):
    assert verify(client, "register", new_email(), bad).status_code == 422


def test_login_requires_the_emailed_code(client, make_user, outbox):
    user = make_user()
    age_codes()
    r = login(client, user.email)
    assert r.status_code == 200 and r.json()["requires_verification"] is True and "access_token" not in r.json()
    assert outbox[-1].kind == "login"
    done = verify(client, "login", user.email, last_code(outbox, user.email))
    assert done.status_code == 200 and done.json()["access_token"]


def test_wrong_password_sends_nothing(client, make_user, outbox):
    user = make_user()
    before = len(outbox)
    assert login(client, user.email, "wrong-password-1").status_code == 401
    assert login(client, new_email()).status_code == 401
    assert len(outbox) == before


def test_pre_existing_account_gets_verified_by_logging_in(client, make_user, outbox):
    user = make_user()
    run("UPDATE users SET email_verified = false, last_login_at = NULL WHERE id=:i", i=user.id)
    age_codes()
    login(client, user.email)
    assert verify(client, "login", user.email, last_code(outbox, user.email)).json()["profile"]["email_verified"] is True


def test_repeated_login_does_not_spam_and_new_code_replaces_old(client, make_user, outbox):
    user = make_user()
    age_codes()
    login(client, user.email)
    first = last_code(outbox, user.email)
    sent = len(outbox)
    login(client, user.email)  # веднага пак: предишният код е жив -> без нов имейл
    assert len(outbox) == sent
    age_codes()
    login(client, user.email)
    second = last_code(outbox, user.email)
    assert len(outbox) == sent + 1
    if first != second:
        assert verify(client, "login", user.email, first).status_code == 400
    assert verify(client, "login", user.email, second).status_code == 200


def test_hourly_cap_on_codes_limits_guessing(client, make_user, settings):
    user = make_user()  # 1 код (register)
    settings(max_codes_per_hour=3)
    statuses = []
    for _ in range(3):
        age_codes()
        statuses.append(login(client, user.email).status_code)
    assert statuses == [200, 200, 429]


def test_resend_has_60s_cooldown_and_works_after_it(client, outbox):
    from app.ratelimit import limiter

    email, _ = register(client)
    resend = lambda: client.post("/api/auth/resend-code", json={"email": email, "purpose": "register"})
    r = resend()
    assert r.status_code == 429 and 0 < int(r.headers["Retry-After"]) <= 60
    limiter.reset()
    age_codes()
    assert resend().status_code == 200
    assert len([m for m in outbox if m.to == email]) == 2
    assert verify(client, "register", email, last_code(outbox, email)).status_code == 200


def test_resend_after_exhausted_attempts_gives_a_fresh_code(client, outbox):
    from app.ratelimit import limiter

    email, _ = register(client)
    first = last_code(outbox, email)
    for _ in range(5):
        verify(client, "register", email, wrong(first))
    limiter.reset()
    client.post("/api/auth/resend-code", json={"email": email, "purpose": "register"})
    assert verify(client, "register", email, last_code(outbox, email)).status_code == 200


def test_resend_cannot_start_a_login_without_the_password(client, make_user, outbox):
    from app.ratelimit import limiter

    user = make_user()
    limiter.reset()
    before = len(outbox)
    for email in (user.email, new_email()):
        r = client.post("/api/auth/resend-code", json={"email": email, "purpose": "login"})
        assert r.status_code == 200 and r.json()["requires_verification"] is True
    assert len(outbox) == before
    assert client.post("/api/auth/resend-code", json={"email": user.email, "purpose": "delete_account"}).status_code == 422


def test_verify_endpoint_is_rate_limited(client, settings):
    settings(rate_verify_per_min=3)
    statuses = [verify(client, "login", new_email(), "000000").status_code for _ in range(4)]
    assert statuses == [400, 400, 400, 429]


def test_abandoned_registration_does_not_block_the_address_forever(client, outbox):
    email, _ = register(client)
    assert register(client, email)[1].status_code == 409  # прясна чакаща регистрация
    age_codes(31 * 60)
    assert register(client, email)[1].status_code == 201
    assert verify(client, "register", email, last_code(outbox, email)).status_code == 200
    age_codes(31 * 60)
    assert register(client, email)[1].status_code == 409  # потвърденият профил не се презаписва


def test_old_account_without_register_code_is_never_replaced(client, make_user):
    user = make_user()
    run("UPDATE users SET email_verified = false, last_login_at = NULL WHERE id=:i", i=user.id)
    run("DELETE FROM email_verification_codes WHERE user_id=:i", i=user.id)
    assert register(client, user.email)[1].status_code == 409


def test_admin_code_can_be_skipped_only_in_development(client, make_user, settings, outbox):
    admin, user = make_user(role="admin"), make_user()
    age_codes()
    assert login(client, admin.email).json()["requires_verification"] is True  # по подразбиране: и админът с код
    settings(skip_admin_email_code=True)
    assert login(client, admin.email).json()["access_token"]
    age_codes()
    assert "access_token" not in login(client, user.email).json()  # потребителите винаги с код
    assert login(client, admin.email, "wrong-password-1").status_code == 401
    settings(app_env="production")
    age_codes()
    assert "access_token" not in login(client, admin.email).json()


def test_suspended_user_cannot_redeem_a_code(client, make_user, outbox):
    user = make_user()
    age_codes()
    login(client, user.email)
    run("UPDATE users SET status='suspended' WHERE id=:i", i=user.id)
    assert verify(client, "login", user.email, last_code(outbox, user.email)).status_code == 403


# ---------------------------------------------------------------- минимизиране на данните
@pytest.mark.parametrize("field", ["phone", "birth_date", "address", "neighborhood"])
def test_unneeded_personal_data_is_not_accepted(client, make_user, field):
    assert register(client, **{field: "x"})[1].status_code == 422
    assert client.put("/api/profile", headers=make_user().headers, json={field: "x"}).status_code == 422


def test_city_and_tools_are_optional(client, outbox):
    email, r = register(client)
    assert r.status_code == 201
    profile = verify(client, "register", email, last_code(outbox, email)).json()["profile"]
    assert profile["city"] == "" and profile["tools"] == [] and profile["email_marketing_opt_in"] is False
    assert "neighborhood" not in profile and profile["bio"] is None


def test_user_table_has_no_phone_birthday_or_street_columns():
    columns = {c for (c,) in rows("SELECT column_name FROM information_schema.columns WHERE table_name IN ('users','profiles')")}
    assert not columns & {"phone", "birth_date", "birthday", "address", "street"}


# ---------------------------------------------------------------- SMTP
class FakeSMTP:
    log: list = []

    def __init__(self, host, port, timeout=None, context=None):
        self.log.append(("connect", host, port, timeout))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def ehlo(self):
        self.log.append(("ehlo",))

    def auth(self, mechanism, authobject):
        self.log.append(("auth", mechanism, self.user, self.password))

    def auth_plain(self, challenge=None):
        return ""

    def starttls(self, context):
        self.log.append(("starttls", context.verify_mode, context.check_hostname))

    def send_message(self, message, from_addr, to_addrs):
        self.log.append(("send", message, from_addr, to_addrs))


@pytest.fixture
def smtp(monkeypatch, settings):
    from pydantic import SecretStr

    FakeSMTP.log = []
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(email_service, "dispatch", REAL_DISPATCH)
    settings(smtp_password=SecretStr("abcd efgh ijkl mnop"), smtp_host="smtp.gmail.com")
    return FakeSMTP.log


def test_smtp_uses_verified_tls_and_the_project_address(smtp, caplog):
    caplog.set_level("DEBUG")
    assert REAL_DISPATCH(email_service.code_mail("someone@real-domain.test", "login", "123456")) is True
    steps = [s[0] for s in smtp]
    assert steps == ["connect", "ehlo", "starttls", "ehlo", "auth", "send"]  # TLS ПРЕДИ паролата
    assert smtp[0][1:] == ("smtp.gmail.com", 587, 15)
    assert smtp[2][1] == ssl.CERT_REQUIRED and smtp[2][2] is True
    assert smtp[4][1:] == ("PLAIN", PROJECT_EMAIL, "abcdefghijklmnop")
    message = smtp[5][1]
    assert smtp[5][2:] == (PROJECT_EMAIL, ["someone@real-domain.test"])  # гол адрес в плика
    assert "вход" in str(message["Subject"]) and message.as_bytes().isascii()  # кирилицата е коректно кодирана
    assert PROJECT_EMAIL in message["From"] and message["To"] == "someone@real-domain.test"
    assert message.get_body(("plain",)).get_content().count("123456") == 1
    assert "123456" in message.get_body(("html",)).get_content()
    assert message["List-Unsubscribe"] is None  # транзакционен имейл
    assert "abcd" not in caplog.text and "123456" not in caplog.text


@pytest.mark.parametrize("raw", ['abcd efgh ijkl mnop', '"abcdefghijklmnop"', "'abcd efgh ijkl mnop'", "  abcdefghijklmnop\t "])
def test_password_is_cleaned_of_spaces_and_quotes(settings, raw):
    from pydantic import SecretStr

    assert settings(smtp_password=SecretStr(raw)).smtp_secret == "abcdefghijklmnop"
    settings(smtp_host="smtp.gmail.com")
    assert email_service.smtp_problems() == []


@pytest.mark.parametrize("raw", ["", "MyRealPass123!ab", "short", "ABCDEFGHIJKLMNOP"])
def test_wrong_looking_password_is_reported_without_showing_it(settings, raw):
    from pydantic import SecretStr

    settings(smtp_password=SecretStr(raw), smtp_host="smtp.gmail.com")
    problems = " ".join(email_service.smtp_problems())
    assert problems and (not raw or raw not in problems)


def test_port_465_uses_implicit_tls(smtp, monkeypatch, settings):
    monkeypatch.setattr(email_service.smtplib, "SMTP_SSL", FakeSMTP)
    settings(smtp_port=465)
    assert REAL_DISPATCH(email_service.code_mail("a@real-domain.test", "login", "123456")) is True
    assert [s[0] for s in smtp] == ["connect", "ehlo", "auth", "send"]


def test_nothing_is_sent_to_demo_domains(smtp):
    for address in ("milena.dimitrova@example.bg", "admin@reuseai.bg", "x@example.com"):
        assert REAL_DISPATCH(email_service.code_mail(address, "login", "123456")) is False
    assert smtp == []


def test_without_password_the_code_goes_to_the_console_only_in_development(monkeypatch, settings, caplog):
    caplog.set_level("DEBUG")
    monkeypatch.setattr(email_service, "_smtp_send", lambda _: pytest.fail("не бива да се изпраща"))
    assert REAL_DISPATCH(email_service.code_mail("a@real-domain.test", "register", "654321")) is False
    assert "654321" in caplog.text
    caplog.clear()
    settings(app_env="production")
    REAL_DISPATCH(email_service.code_mail("a@real-domain.test", "register", "112233"))
    assert "112233" not in caplog.text


@pytest.mark.parametrize("env,code_in_log", [("development", True), ("production", False)])
def test_smtp_failure_is_logged_without_secrets_and_never_raises(smtp, monkeypatch, caplog, settings, env, code_in_log):
    def refuse(self, mechanism, authobject):
        raise smtplib.SMTPAuthenticationError(534, b"app password required " + self.password.encode())

    monkeypatch.setattr(FakeSMTP, "auth", refuse)
    settings(app_env=env)
    caplog.set_level("DEBUG")
    assert REAL_DISPATCH(email_service.code_mail("a@real-domain.test", "login", "123456")) is False
    assert "534" in caplog.text and "apppasswords" in caplog.text and "abcdefgh" not in caplog.text
    assert ("123456" in caplog.text) is code_in_log  # паролата никога; кодът само локално


def test_no_smtp_password_is_hardcoded_anywhere():
    from conftest import ROOT

    example = (ROOT / "backend-python/.env.example").read_text(encoding="utf-8")
    assert "\nSMTP_PASSWORD=\n" in example.replace("\r\n", "\n")
    from app.config import Settings

    assert Settings.model_fields["smtp_password"].default.get_secret_value() == ""
    assert Settings.model_fields["smtp_user"].default == PROJECT_EMAIL
    assert Settings.model_fields["admin_contact_email"].default == PROJECT_EMAIL
    assert Settings.model_fields["email_from"].default == f"ReUse AI <{PROJECT_EMAIL}>"
    assert (Settings.model_fields["smtp_host"].default, Settings.model_fields["smtp_port"].default) == ("smtp.gmail.com", 587)


def test_header_injection_is_impossible():
    mail = email_service.Mail(to="a@b.test", subject="x\r\nBcc: evil@x.test", text="t", html="<p>t</p>", kind="k")
    with pytest.raises(ValueError):
        email_service.build_message(mail)


# ---------------------------------------------------------------- отписване
def opt_state(user_id):
    return rows("SELECT email_marketing_opt_in, unsubscribed_at IS NOT NULL FROM users WHERE id=:i", i=user_id)[0]


def test_settings_toggle_and_signed_link(client, make_user, outbox):
    user = make_user()
    toggle = lambda value: client.post("/api/auth/unsubscribe", headers=user.headers, json={"opt_in": value})
    assert toggle(True).json() == {"email_marketing_opt_in": True}
    assert opt_state(user.id) == (True, False)
    welcome = outbox[-1]
    assert welcome.kind == "informational" and welcome.unsubscribe_url in welcome.text and "token=" in welcome.unsubscribe_url
    message = email_service.build_message(welcome)
    assert message["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"

    page = client.get(welcome.unsubscribe_url.replace("http://testserver", ""))
    assert page.status_code == 200 and "Отписан" in page.text and page.headers["Cache-Control"] == "no-store"
    assert opt_state(user.id) == (False, True)


def test_one_click_post_with_form_body(client, make_user):
    user = make_user()
    client.post("/api/auth/unsubscribe", headers=user.headers, json={"opt_in": True})
    r = client.post(f"/api/auth/unsubscribe?token={unsubscribe.make_token(uuid.UUID(user.id))}",
                    content=b"List-Unsubscribe=One-Click", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 200 and opt_state(user.id)[0] is False


def test_token_can_only_opt_out(client, make_user):
    user = make_user()
    token = unsubscribe.make_token(uuid.UUID(user.id))
    r = client.post("/api/auth/unsubscribe", json={"token": token, "opt_in": True})
    assert r.json() == {"email_marketing_opt_in": False} and opt_state(user.id)[0] is False


@pytest.mark.parametrize("token", ["", "x", "a" * 32 + "." + "b" * 43, "<script>alert(1)</script>"])
def test_forged_unsubscribe_tokens_rejected_and_not_reflected(client, token):
    r = client.get("/api/auth/unsubscribe", params={"token": token})
    assert r.status_code == 400 and "<script>" not in r.text
    assert client.post("/api/auth/unsubscribe", json={"token": token or "x"}).status_code == 400


def test_token_of_one_user_cannot_be_retargeted(client, make_user):
    a, b = make_user(), make_user()
    client.post("/api/auth/unsubscribe", headers=b.headers, json={"opt_in": True})
    signature = unsubscribe.make_token(uuid.UUID(a.id)).split(".")[1]
    assert client.get("/api/auth/unsubscribe", params={"token": f"{uuid.UUID(b.id).hex}.{signature}"}).status_code == 400
    assert opt_state(b.id)[0] is True


def test_unsubscribe_needs_token_or_login(client):
    assert client.post("/api/auth/unsubscribe", json={}).status_code == 401
    assert client.post("/api/auth/unsubscribe", headers={"Authorization": "Bearer junk"}, json={}).status_code == 401


def test_unsubscribe_request_by_email_sends_link_to_that_address_only(client, make_user, outbox):
    user, other = make_user(), make_user()
    client.post("/api/auth/unsubscribe", headers=user.headers, json={"opt_in": True})
    before = len(outbox)
    answers = [client.post("/api/public/unsubscribe-request", json={"email": e}).json() for e in (user.email, other.email, new_email())]
    assert answers == [{"requested": True}] * 3
    assert [m.to for m in outbox[before:]] == [user.email] and opt_state(user.id)[0] is True  # още не е отписан


# ---------------------------------------------------------------- изтриване на профил
def delete_me(client, account, **body):
    return client.request("DELETE", "/api/profile/me", headers=account.headers, json=body)


def test_delete_removes_every_row_and_file_and_fixes_counters(client, make_user, scan, outbox):
    victim, neighbour, admin = make_user(), make_user(), make_user(role="admin")
    own_scan = scan(victim)
    photo = stored_photo(own_scan["id"])
    other_scan = scan(neighbour)
    posts = {}
    for who, s in ((victim, own_scan), (neighbour, other_scan)):
        posts[who.id] = client.post("/api/hub/posts", headers=who.headers, json={"ai_idea_id": upcycle_id(s)}).json()["id"]
        client.patch(f"/api/admin/hub-posts/{posts[who.id]}", headers=admin.headers, json={"action": "approve"})
    theirs = posts[neighbour.id]
    client.post(f"/api/hub/posts/{theirs}/like", headers=victim.headers)
    client.post(f"/api/hub/posts/{theirs}/comments", headers=victim.headers, json={"body": "мой коментар"})
    client.post(f"/api/hub/posts/{posts[victim.id]}/comments", headers=neighbour.headers, json={"body": "под твоята"})
    client.post("/api/public/admin-request", json={"full_name": "Жертва", "email": victim.email, "reason": "Искам да помагам много."})
    assert photo.exists()

    assert delete_me(client, victim, password=PASSWORD).json() == {"deleted": True}

    assert not photo.exists()
    for table, column in [("users", "id"), ("profiles", "user_id"), ("user_settings", "user_id"), ("scanned_items", "user_id"),
                          ("hub_posts", "author_id"), ("hub_comments", "author_id"), ("hub_post_likes", "user_id"),
                          ("email_verification_codes", "user_id"), ("idempotency_keys", "user_id")]:
        assert count(table, victim.id, column) == 0, table
    assert rows("SELECT count(*) FROM ai_ideas WHERE scanned_item_id=:s", s=own_scan["id"])[0][0] == 0
    assert rows("SELECT count(*) FROM admin_applications WHERE email_blind_index=:e", e=bidx(victim.email))[0][0] == 0
    assert rows("SELECT likes_count, comments_count FROM hub_posts WHERE id=:p", p=theirs)[0] == (0, 0)
    assert rows("SELECT count(*) FROM ai_usage_logs WHERE user_id IS NULL")[0][0] == 1  # анонимно, за таваните
    assert outbox[-1].kind == "account_deleted" and outbox[-1].to == victim.email
    assert client.get("/api/auth/me", headers=victim.headers).status_code == 401
    # съседът не е засегнат
    assert count("scanned_items", neighbour.id) == 1
    assert stored_photo(other_scan["id"]).exists()


def test_delete_with_emailed_code(client, make_user, outbox):
    user = make_user()
    assert client.post("/api/profile/me/delete-code", headers=user.headers).json() == {"sent": True}
    code = last_code(outbox, user.email)
    assert outbox[-1].kind == "delete_account"
    assert delete_me(client, user, code=wrong(code)).status_code == 403
    assert delete_me(client, user, code=code).status_code == 200
    assert count("users", user.id, "id") == 0


def test_delete_requires_proof(client, make_user, outbox):
    user = make_user()
    assert delete_me(client, user).status_code == 422
    assert delete_me(client, user, password="wrong-password-1").status_code == 403
    assert client.request("DELETE", "/api/profile/me", json={"password": PASSWORD}).status_code == 401
    age_codes()
    login(client, user.email)  # код за ВХОД не става за изтриване
    assert delete_me(client, user, code=last_code(outbox, user.email)).status_code == 403
    assert count("users", user.id, "id") == 1


def test_delete_password_guessing_is_limited(client, make_user, settings):
    user = make_user()
    settings(rate_verify_per_min=3)
    statuses = [delete_me(client, user, password="wrong-password-1").status_code for _ in range(4)]
    assert statuses == [403, 403, 403, 429]


def test_admin_cannot_self_delete(client, make_user):
    admin = make_user(role="admin")
    assert delete_me(client, admin, password=PASSWORD).status_code == 400


def test_deleted_demo_account_is_not_resurrected_by_restart(client):
    demo = "00000001-0000-4000-8000-000000000006"
    run("DELETE FROM users WHERE id=:i", i=demo)
    init_db()
    assert count("users", demo, "id") == 0


# ---------------------------------------------------------------- публични крайни точки
def test_public_stats_are_aggregates_only(client, make_user):
    make_user("Тайно Име")
    r = client.get("/api/public/stats")
    assert r.status_code == 200 and set(r.json()) == {"items_scanned", "co2_saved_kg", "hub_ideas"}
    assert all(isinstance(v, (int, float)) for v in r.json().values())
    assert "@" not in r.text and "Тайно" not in r.text


def application(client, **changes):
    body = {"full_name": "Мария Иванова", "email": new_email(), "city": "Русе",
            "reason": "Искам да помагам с модерацията.", "experience": "2 години доброволец."} | changes
    return body, client.post("/api/public/admin-request", json=body)


def test_admin_request_is_saved_and_emailed_to_the_project(client, outbox):
    body, r = application(client)
    assert r.status_code == 201 and r.json() == {"received": True}
    saved = rows("SELECT full_name, city, status FROM admin_applications WHERE email_blind_index=:e", e=bidx(body["email"]))
    assert saved == [("Мария Иванова", "Русе", "new")]
    mail = outbox[-1]
    assert mail.to == PROJECT_EMAIL and mail.reply_to == body["email"] and "Мария Иванова" in mail.text
    assert email_service.build_message(mail)["Reply-To"] == body["email"]
    assert not any(m.to == body["email"] for m in outbox)  # формата не праща поща на чужди адреси


def test_markup_in_application_is_escaped_in_the_email(client, outbox):
    application(client, reason="<img src=x onerror=alert(1)> искам админ")
    assert "<img" not in outbox[-1].html and "&lt;img" in outbox[-1].html


@pytest.mark.parametrize("changes", [
    {"full_name": "<script>"}, {"full_name": "a"}, {"full_name": "x" * 81}, {"email": "not-an-email"},
    {"email": "a@b.com\r\nBcc: x@y.com"}, {"reason": "кратко"}, {"reason": "x" * 1001}, {"experience": "x" * 1001},
    {"city": "<b>"}, {"status": "approved"}, {"__proto__": 1},
])
def test_invalid_applications_rejected(client, outbox, changes):
    before = len(outbox)
    assert application(client, **changes)[1].status_code == 422
    assert len(outbox) == before


def test_header_characters_in_name_are_neutralised(client, outbox):
    application(client, full_name="Иван\r\nBcc: evil@x.com")
    message = email_service.build_message(outbox[-1])
    assert message["Bcc"] is None and "\n" not in outbox[-1].subject


def test_double_submit_is_stored_once(client, outbox):
    body, _ = application(client)
    before = len(outbox)
    assert client.post("/api/public/admin-request", json=body).status_code == 201
    assert rows("SELECT count(*) FROM admin_applications WHERE email_blind_index=:e", e=bidx(body["email"]))[0][0] == 1
    assert len(outbox) == before


def test_application_rate_limits(client, settings):
    email = new_email()
    statuses = [application(client, email=email, reason=f"Причина номер {i} тук.")[1].status_code for i in range(4)]
    assert statuses == [201, 201, 201, 429]  # 3 на имейл за ден
    settings(rate_admin_request_per_hour=1)
    from app.ratelimit import limiter

    limiter.reset()
    assert [application(client)[1].status_code for _ in range(2)] == [201, 429]


def test_daily_cap_on_alert_emails_still_saves(client, settings, outbox):
    settings(max_admin_request_emails_per_day=1)
    before = len(outbox)
    bodies = [application(client)[0] for _ in range(3)]
    assert len(outbox) - before == 1
    assert all(rows("SELECT count(*) FROM admin_applications WHERE email_blind_index=:e", e=bidx(b["email"]))[0][0] == 1 for b in bodies)


def test_admin_reviews_applications(client, make_user):
    admin = make_user(role="admin")
    body, _ = application(client)
    listing = client.get("/api/admin/applications", params={"status": "new", "limit": 50}, headers=admin.headers).json()
    row = next(a for a in listing["items"] if a["email"] == body["email"])
    url = f"/api/admin/applications/{row['id']}"
    assert client.patch(url, headers=admin.headers, json={"status": "approved"}).json()["status"] == "approved"
    assert rows("SELECT count(*) FROM users WHERE email_blind_index=:e", e=bidx(body["email"]))[0][0] == 0  # без автоматични права
    assert client.patch(url, headers=admin.headers, json={"status": "owner"}).status_code == 422
    assert client.delete(url, headers=admin.headers).status_code == 200
    assert client.patch(url, headers=admin.headers, json={"status": "new"}).status_code == 404
