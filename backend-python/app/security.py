"""Пароли (bcrypt) и JWT. Ограничаването на заявки е в ratelimit.py."""
import hmac
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import get_settings

ALGORITHM = "HS256"  # фиксиран: никога не се взима от заглавката на токена
TOKEN_TYPE = "access"
REQUIRED_CLAIMS = ["sub", "role", "exp", "iat", "type"]
ROLES = ("user", "moderator", "admin")
_MAX_TOKEN_LENGTH = 4096
_BCRYPT_ROUNDS = 12

# Фиктивен хеш със същата цена — за константно време, когато имейлът не съществува.
_DUMMY_HASH = bcrypt.hashpw(uuid.uuid4().hex.encode(), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    """Винаги прави bcrypt проверка (дори без потребител), за да не се разкриват имейли по времето на отговора."""
    try:
        ok = bcrypt.checkpw(password.encode("utf-8")[:72], (password_hash or _DUMMY_HASH).encode())
    except ValueError:
        return False
    return ok and password_hash is not None


def create_token(user_id: str, role: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "sub": user_id,
        "role": role,
        "type": TOKEN_TYPE,
        "iat": now,
        "exp": now + timedelta(minutes=s.jwt_expire_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(claims, s.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    """Само HS256 (alg=none и подмяна на алгоритъм се отхвърлят); всички claims са задължителни."""
    if len(token) > _MAX_TOKEN_LENGTH:
        raise jwt.InvalidTokenError("token too long")
    payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM], options={"require": REQUIRED_CLAIMS})
    kind = payload["type"]
    if not isinstance(kind, str) or not hmac.compare_digest(kind.encode(), TOKEN_TYPE.encode()):
        raise jwt.InvalidTokenError("unexpected token type")
    if payload["role"] not in ROLES:
        raise jwt.InvalidTokenError("unexpected role")
    return payload
