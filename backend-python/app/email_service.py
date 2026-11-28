"""Имейли от reuseai.project@gmail.com. Три пътя, по ред; следващият се пробва само ако предният се провали:
  1. EMAIL_WEBHOOK_URL — подписана HTTPS заявка към Google Apps Script (работи и на безплатния Render);
  2. BREVO_API_KEY     — HTTPS API на Brevo;
  3. SMTP_PASSWORD     — SMTP с TLS (локално; безплатният Render блокира SMTP).

* Тайните идват само от средата / .env и никога не се записват в лог.
* Изпращането става във фонова задача, след HTTP отговора.
* Без нито един настроен път (или към демо домейн) НИЩО не се изпраща. Тогава, както и при неуспешно изпращане,
  САМО в development кодът се изписва в конзолата. В production код никога не се логва и не се връща от API-то.
* Всеки потребителски текст в HTML минава през html.escape (без шаблонен енджин).
"""
import hashlib
import hmac
import html
import json
import logging
import secrets
import smtplib
import ssl
import time
from contextlib import contextmanager
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from urllib.parse import urlsplit

import httpx

from . import unsubscribe
from .config import get_settings

log = logging.getLogger("reuse_ai.email")
_TIMEOUT = 15
_WEBHOOK_TIMEOUT = 30  # Apps Script "загрява" бавно
_WEBHOOK_HINTS = {
    "not-configured": "в Apps Script липсва Script property WEBHOOK_SECRET",
    "bad-signature": "EMAIL_WEBHOOK_SECRET не съвпада с WEBHOOK_SECRET в Apps Script",
    "stale": "часовникът на сървъра е изместен",
    "replay": "заявката вече е обработена",
    "quota": "изчерпан дневен лимит на Gmail",
    "bad-recipient": "невалиден получател",
    "bad-request": "стара версия на скрипта — направи New version на deployment-а",
    "failed": "скриптът гръмна — виж Executions в script.google.com",
    "login-page": "Web app-ът не е с достъп Anyone (или адресът не завършва на /exec)",
    "not-json": "адресът не е на Web app-а (върна страница вместо отговор)",
}


class WebhookError(ValueError):
    """Отказ от уебхука; носи само кратък код от _WEBHOOK_HINTS."""


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    text: str
    html: str
    kind: str
    dev_code: str | None = None  # само за конзолата в development
    reply_to: str | None = None
    unsubscribe_url: str | None = None


def _mask(address: str) -> str:
    name, _, domain = address.partition("@")
    return f"{name[:2]}***@{domain}"


def build_message(mail: Mail) -> EmailMessage:
    msg = EmailMessage()  # отхвърля нов ред в заглавка (header injection)
    msg["From"] = get_settings().email_from
    msg["To"] = mail.to
    msg["Subject"] = mail.subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=parseaddr(get_settings().email_from)[1].rpartition("@")[2] or None)
    if mail.reply_to:
        msg["Reply-To"] = mail.reply_to
    if mail.unsubscribe_url:
        msg["List-Unsubscribe"] = f"<{mail.unsubscribe_url}>"
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(mail.text)
    msg.add_alternative(mail.html, subtype="html")
    return msg


def _authenticate(smtp: smtplib.SMTP) -> None:
    """Един механизъм (AUTH PLAIN). smtp.login() опитва още след отказ, Gmail затваря връзката и истинският код
    (напр. 534 / 535) се губи зад "SMTPServerDisconnected"."""
    s = get_settings()
    smtp.user, smtp.password = s.smtp_user, s.smtp_secret
    smtp.auth("PLAIN", smtp.auth_plain)


@contextmanager
def _session():
    """Криптирана и удостоверена SMTP сесия: 465 = TLS от самото начало, иначе STARTTLS."""
    s = get_settings()
    context = ssl.create_default_context()  # проверява сертификата и името на сървъра
    if s.smtp_port == 465:
        with smtplib.SMTP_SSL(s.smtp_host, 465, timeout=_TIMEOUT, context=context) as smtp:
            smtp.ehlo()
            _authenticate(smtp)
            yield smtp
        return
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=_TIMEOUT) as smtp:
        smtp.ehlo()
        smtp.starttls(context=context)  # без TLS -> грешка; паролата никога не тръгва открито
        smtp.ehlo()
        _authenticate(smtp)
        yield smtp


def _smtp_send(msg: EmailMessage) -> None:
    with _session() as smtp:
        # Пликът носи само голия адрес; "Име <адрес>" остава в заглавката From.
        smtp.send_message(msg, from_addr=get_settings().smtp_user, to_addrs=[parseaddr(msg["To"])[1]])


def explain(error: Exception) -> str:
    """Безопасно за лог обяснение: тип + SMTP код, без съобщения от сървъра и без тайни."""
    if isinstance(error, WebhookError):
        return f"WebhookError {error} — {_WEBHOOK_HINTS.get(str(error), 'отказана заявка')}"
    code = getattr(error, "smtp_code", None) or getattr(getattr(error, "response", None), "status_code", None)
    hints = {
        534: "паролата е обикновена, а Gmail иска парола за приложения: myaccount.google.com/apppasswords",
        535: "грешен имейл или парола за приложения (създай нова за SMTP_USER)",
        550: "получателят или подателят е отхвърлен",
        401: "невалиден BREVO_API_KEY",
    }
    hint = hints.get(code, "")
    if isinstance(error, TimeoutError):
        hint = "изтече времето: порт 587/465 е блокиран (защитна стена или хостинг като безплатния Render)"
    return " ".join(str(part) for part in (type(error).__name__, code or "", f"— {hint}" if hint else "") if part)


def smtp_problems() -> list[str]:
    """Проверки на настройката без да се показва паролата."""
    s = get_settings()
    if s.email_webhook_url or s.brevo_api_key.get_secret_value():
        return []
    problems, secret = [], s.smtp_secret
    if not secret:
        return ["SMTP_PASSWORD, EMAIL_WEBHOOK_URL и BREVO_API_KEY са празни — имейли не се изпращат."]
    if not s.smtp_user:
        problems.append("SMTP_USER е празен.")
    if "gmail" in s.smtp_host.lower():
        if not (len(secret) == 16 and secret.isascii() and secret.isalpha() and secret.islower()):
            found = f"сега е с {len(secret)} знака" if len(secret) != 16 else "сега съдържа не само малки букви"
            problems.append(f"SMTP_PASSWORD не прилича на Gmail парола за приложения (тя е точно 16 малки латински букви; "
                            f"{found}). Създай я на myaccount.google.com/apppasswords за {s.smtp_user}.")
        if parseaddr(s.email_from)[1].lower() != s.smtp_user.lower():
            problems.append("EMAIL_FROM е различен адрес от SMTP_USER — Gmail ще го замени или откаже.")
    return problems


def startup_report() -> list[str]:
    """Редове за лога при старт: кои пътища за имейл вижда сървърът (без стойности и тайни)."""
    names = [name for name, _ in _transports()]
    lines = [f"пътища за изпращане: {' -> '.join(names) or 'НЯМА'}"]
    if names == ["smtp"] and get_settings().render_external_hostname:
        lines.append("на Render само SMTP: безплатният план блокира портове 25/465/587 и кодовете няма да пристигат. "
                     "Задай EMAIL_WEBHOOK_URL и EMAIL_WEBHOOK_SECRET (или BREVO_API_KEY).")
    return lines + smtp_problems()


def _brevo_send(mail: Mail) -> None:
    """HTTPS вместо SMTP (хостинг с блокирани SMTP портове). Подателят трябва да е потвърден в Brevo."""
    s = get_settings()
    name, address = parseaddr(s.email_from)
    body = {"sender": {"name": name or "ReUse AI", "email": address}, "to": [{"email": mail.to}],
            "subject": mail.subject, "textContent": mail.text, "htmlContent": mail.html}
    if mail.reply_to:
        body["replyTo"] = {"email": mail.reply_to}
    if mail.unsubscribe_url:
        body["headers"] = {"List-Unsubscribe": f"<{mail.unsubscribe_url}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}
    httpx.post("https://api.brevo.com/v3/smtp/email", json=body, timeout=_TIMEOUT,
               headers={"api-key": s.brevo_api_key.get_secret_value()}).raise_for_status()


def _redirect_is_safe(location: str, webhook: str) -> bool:
    """Apps Script отговаря с 302 към googleusercontent.com. Другаде (напр. вход в Google) не отиваме."""
    target, origin = urlsplit(location), urlsplit(webhook)
    if target.scheme == "https" and target.hostname in ("script.googleusercontent.com", "script.google.com"):
        return True
    return (target.scheme, target.netloc) == (origin.scheme, origin.netloc)


def webhook_request(data: dict) -> dict:
    """Подписана заявка: {"payload": JSON низ, "signature": HMAC-SHA256 на низа}. ts + nonce пазят от повторение."""
    s = get_settings()
    payload = json.dumps({**data, "ts": int(time.time()), "nonce": secrets.token_hex(16)})  # чист ASCII
    signature = hmac.new(s.webhook_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    response = httpx.post(s.email_webhook_url, json={"payload": payload, "signature": signature}, timeout=_WEBHOOK_TIMEOUT)
    if response.status_code in (301, 302, 303):  # отговорът се взима с GET; тялото не се праща повторно
        location = response.headers.get("location", "")
        if not _redirect_is_safe(location, s.email_webhook_url):
            raise WebhookError("login-page")
        response = httpx.get(location, timeout=_WEBHOOK_TIMEOUT)
    response.raise_for_status()
    try:
        reply = response.json()
    except ValueError:
        raise WebhookError("not-json") from None
    if not isinstance(reply, dict) or reply.get("ok") is not True:
        code = reply.get("error") if isinstance(reply, dict) else None
        raise WebhookError(code if code in _WEBHOOK_HINTS else "failed")
    return reply


def _webhook_send(mail: Mail) -> None:
    webhook_request({"action": "send", "to": mail.to, "subject": mail.subject, "text": mail.text, "html": mail.html,
                     "replyTo": mail.reply_to or ""})


def _transports() -> list:
    s = get_settings()
    chain = []
    if s.email_webhook_url:
        chain.append(("webhook", _webhook_send))
    if s.brevo_api_key.get_secret_value():
        chain.append(("brevo", _brevo_send))
    if s.smtp_secret:
        chain.append(("smtp", lambda mail: _smtp_send(build_message(mail))))
    return chain


_SEND_ERRORS = (OSError, smtplib.SMTPException, ValueError, httpx.HTTPError)


def dispatch(mail: Mail) -> bool:
    """Връща True само ако някой от пътищата е приел писмото. Никога не вдига изключение (фонова задача)."""
    s = get_settings()
    local_only = mail.to.rpartition("@")[2].lower() in s.local_only_domains
    chain = _transports()
    if not chain or local_only:
        reason = "демо домейн" if local_only else "няма SMTP_PASSWORD, EMAIL_WEBHOOK_URL или BREVO_API_KEY"
        if s.app_env == "development" and mail.dev_code:
            log.warning("[DEV] Код за %s (%s): %s  — не е изпратен имейл (%s).", mail.to, mail.kind, mail.dev_code, reason)
        else:
            log.warning("Имейл '%s' до %s не е изпратен (%s).", mail.kind, _mask(mail.to), reason)
        return False
    try:
        build_message(mail)  # една и съща проверка срещу header injection за всички пътища
    except ValueError as e:
        log.error("Имейл '%s' е отхвърлен: %s", mail.kind, explain(e))
        return False
    for name, send in chain:
        try:
            send(mail)
        except _SEND_ERRORS as e:
            log.error("Имейл '%s' до %s се провали (%s): %s", mail.kind, _mask(mail.to), name, explain(e))
            continue
        log.info("Имейл '%s' изпратен до %s (%s).", mail.kind, _mask(mail.to), name)
        return True
    # Само в development: грешна настройка не бива да заключва локалния вход.
    if s.app_env == "development" and mail.dev_code:
        log.warning("[DEV] Код за %s (%s): %s  — изпращането се провали, провери настройката за имейл.",
                    mail.to, mail.kind, mail.dev_code)
    return False


# ---------------------------------------------------------------- съдържание
def _layout(title: str, paragraphs: list[str], code: str | None = None, footer_link: tuple[str, str] | None = None) -> tuple[str, str]:
    """Връща (обикновен текст, HTML). Всички стойности се екранират."""
    contact = get_settings().admin_contact_email
    text = [title, "", *paragraphs]
    body = [f'<h1 style="margin:0 0 16px;font-size:20px;color:#1F2922">{html.escape(title)}</h1>']
    body += [f'<p style="margin:0 0 12px;white-space:pre-line">{html.escape(p)}</p>' for p in paragraphs]
    if code:
        text += ["", f"Код: {code}"]
        body.append('<p style="margin:20px 0;font-size:32px;letter-spacing:8px;font-weight:700;color:#3B6E52;'
                    f'background:#E8EDE3;border-radius:12px;padding:16px;text-align:center">{html.escape(code)}</p>')
    text += ["", f"ReUse AI · {contact}"]
    footer = f"ReUse AI · {html.escape(contact)}"
    if footer_link:
        label, url = footer_link
        text.append(f"{label}: {url}")
        footer += f' · <a href="{html.escape(url, quote=True)}" style="color:#C27852">{html.escape(label)}</a>'
    page = (
        '<!doctype html><html lang="bg"><body style="margin:0;background:#F5F6F0;padding:24px;'
        'font-family:Arial,sans-serif;color:#1F2922;line-height:1.5">'
        '<div style="max-width:520px;margin:0 auto;background:#FCFDF9;border:1px solid #DCE2D5;border-radius:16px;padding:28px">'
        f'{"".join(body)}<p style="margin:24px 0 0;font-size:12px;color:#5B675E">{footer}</p></div></body></html>'
    )
    return "\n".join(text), page


_CODE_COPY = {
    "register": ("Потвърди профила си", "Въведи този код в ReUse AI, за да завършиш регистрацията."),
    "login": ("Код за вход", "Въведи този код в ReUse AI, за да влезеш."),
    "delete_account": ("Код за изтриване на профила", "Въведи този код, САМО ако искаш да изтриеш профила и всичките си данни. Действието е необратимо."),
}


def code_mail(to: str, purpose: str, code: str) -> Mail:
    title, intro = _CODE_COPY[purpose]
    minutes = get_settings().code_ttl_minutes
    paragraphs = [intro, f"Кодът важи {minutes} минути и може да се използва само веднъж.",
                  "Ако не си поискал/а този код, просто не прави нищо. Никога не го споделяй с друг."]
    text, page = _layout(title, paragraphs, code=code)
    return Mail(to=to, subject=f"ReUse AI: {title.lower()}", text=text, html=page, kind=purpose, dev_code=code)


def account_deleted_mail(to: str) -> Mail:
    text, page = _layout("Профилът ти е изтрит", [
        "Изтрихме профила ти в ReUse AI заедно с твоите сканирания, снимки, публикации и коментари.",
        "Копия може да остават в архиви на базата, докато бъдат презаписани.",
        "Ако не си ти — пиши ни веднага.",
    ])
    return Mail(to=to, subject="ReUse AI: профилът ти е изтрит", text=text, html=page, kind="account_deleted")


def informational_mail(user_id, to: str, subject: str, title: str, paragraphs: list[str]) -> Mail:
    """ЕДИНСТВЕНИЯТ начин за информационни/дайджест имейли: винаги с подписан линк за отписване."""
    url = unsubscribe.link(user_id)
    text, page = _layout(title, paragraphs, footer_link=("Отпиши се", url))
    return Mail(to=to, subject=subject, text=text, html=page, kind="informational", unsubscribe_url=url)


def unsubscribe_link_mail(user_id, to: str) -> Mail:
    return informational_mail(user_id, to, "ReUse AI: отписване от имейли", "Отписване от имейли", [
        "Получихме заявка за отписване от информационните имейли на този адрес.",
        "Натисни „Отпиши се“ по-долу, за да потвърдиш. Кодовете за вход ще продължат да идват.",
    ])


def admin_application_mail(application) -> Mail:
    paragraphs = [
        f"Име: {application.full_name}",
        f"Имейл: {application.email}",
        f"Град: {application.city or '—'}",
        f"Защо иска да стане админ:\n{application.reason}",
        f"Опит:\n{application.experience or '—'}",
        "Статусът се сменя в админ панела → „Кандидатури“. Одобрението НЕ дава права автоматично.",
    ]
    text, page = _layout("Нова кандидатура за админ", paragraphs)
    return Mail(to=get_settings().admin_contact_email, subject=f"ReUse AI: кандидатура от {application.full_name}",
                text=text, html=page, kind="admin_application", reply_to=application.email)


def main(argv: list[str]) -> int:
    """python -m app.email_service check   -> само проверка на уебхука / SMTP входа (нищо не се изпраща)
    python -m app.email_service test    -> един тестов имейл до ADMIN_CONTACT_EMAIL (собствената поща на проекта)"""
    import sys

    sys.stdout.reconfigure(errors="replace")  # cp1252 console
    s = get_settings()
    if argv[:1] not in (["check"], ["test"]):
        print(main.__doc__)
        return 2
    for problem in smtp_problems():
        print("[!]", problem)
    chain = [name for name, _ in _transports()]
    if not chain:
        return 1
    print("Пътища за изпращане: " + " -> ".join(chain))
    try:
        if chain[0] == "webhook":
            left = webhook_request({"action": "ping"}).get("remaining")
            print(f"OK: уебхукът прие подписа; остават {left} имейла за днес.")
        elif chain[0] == "smtp":
            with _session():
                pass
            print(f"OK: TLS и вход в {s.smtp_host}:{s.smtp_port} като {s.smtp_user}.")
    except _SEND_ERRORS as e:
        print(f"{'SMTP входът' if chain[0] == 'smtp' else 'Уебхукът'} се провали: {explain(e)}")
        return 1
    if argv[0] == "test":
        text, page = _layout("Тестов имейл", ["Изпращането на имейли от ReUse AI работи. Не е нужно да правиш нищо."])
        sent = dispatch(Mail(to=s.admin_contact_email, subject="ReUse AI: тестов имейл", text=text, html=page, kind="test"))
        print(f"Тестовият имейл до {s.admin_contact_email}: {'приет от сървъра' if sent else 'НЕ е изпратен'}")
        return 0 if sent else 1
    return 0


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main(sys.argv[1:]))
