"""Подписани (HMAC-SHA256) линкове за отписване. Токенът позволява САМО отписване на един потребител.

Без срок на валидност нарочно: линк в стар имейл трябва да продължи да работи.
"""
import base64
import hashlib
import hmac
import uuid

from .config import get_settings


def _sign(user_id: uuid.UUID) -> str:
    key = hmac.new(get_settings().jwt_secret.encode(), b"unsubscribe-key", hashlib.sha256).digest()
    digest = hmac.new(key, user_id.bytes, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def make_token(user_id: uuid.UUID) -> str:
    return f"{user_id.hex}.{_sign(user_id)}"


def read_token(token: str) -> uuid.UUID | None:
    identifier, _, signature = token.partition(".")
    if len(identifier) != 32 or len(signature) != 43:
        return None
    try:
        user_id = uuid.UUID(hex=identifier)
    except ValueError:
        return None
    return user_id if hmac.compare_digest(signature.encode(), _sign(user_id).encode()) else None


def link(user_id: uuid.UUID) -> str:
    s = get_settings()
    base = s.render_external_url if s.render_external_url else s.public_api_url
    return f"{base.rstrip('/')}/api/auth/unsubscribe?token={make_token(user_id)}"
