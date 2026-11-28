"""Проверка на Cloudflare Turnstile токен (еднократен) на сървъра.

Без TURNSTILE_SECRET_KEY: в development проверката се пропуска; в production заявката се отказва (fail closed).
При недостъпен Cloudflare също се отказва.
"""
import logging

import httpx
from fastapi import HTTPException

from .config import get_settings

log = logging.getLogger("reuse_ai.turnstile")


def require_human(token: str | None, ip: str) -> None:
    s = get_settings()
    secret = s.turnstile_secret_key.get_secret_value()
    if not secret:
        if s.app_env == "development":
            return
        raise HTTPException(status_code=503, detail="Формата временно не приема заявки.")
    failed = HTTPException(status_code=403, detail="Проверката „не съм робот“ не мина. Опитай пак.")
    if not token:
        raise failed
    try:
        response = httpx.post(s.turnstile_verify_url, data={"secret": secret, "response": token, "remoteip": ip}, timeout=10)
        response.raise_for_status()
        success = response.json().get("success") is True
    except (httpx.HTTPError, ValueError, AttributeError) as e:
        log.warning("Turnstile проверката не успя: %s", type(e).__name__)
        raise HTTPException(status_code=503, detail="Проверката временно не работи. Опитай след малко.")
    if not success:
        raise failed
