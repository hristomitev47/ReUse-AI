"""Еднократни 6-цифрени кодове по имейл.

* Генерирани с `secrets`; в базата е само HMAC-SHA256 (ключът е производен на JWT_SECRET, така че изтекла база
  не позволява офлайн познаване на 10^6 комбинации).
* Един жив код на (потребител, цел); нов код обезсилва стария. Еднократна употреба (used_at) -> без replay.
* До 5 опита на код и до MAX_CODES_PER_HOUR кода на час -> най-много 25 предположения на час.
"""
import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .models import EmailVerificationCode as Code
from .models import User

MAX_ATTEMPTS = 5


class TooManyCodes(Exception):
    retry_after = 3600


def _hash(purpose: str, user_id, code: str) -> str:
    key = hmac.new(get_settings().jwt_secret.encode(), b"email-code-key", hashlib.sha256).digest()
    return hmac.new(key, f"{purpose}:{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _latest(db: Session, user_id, purpose: str):
    return db.execute(
        select(Code, func.now()).where(Code.user_id == user_id, Code.purpose == purpose)
        .order_by(Code.created_at.desc(), Code.id.desc()).limit(1).with_for_update(of=Code)
    ).first()


def issue(db: Session, user: User, purpose: str) -> str | None:
    """Връща нов код (и commit-ва) или None, ако предишният е жив и е изпратен преди по-малко от cooldown."""
    s = get_settings()
    db.execute(select(User.id).where(User.id == user.id).with_for_update())  # паралелни заявки -> един по един
    row = _latest(db, user.id, purpose)
    if row:
        last, now = row
        alive = last.used_at is None and last.attempts_left > 0 and last.expires_at > now
        if alive and now - last.created_at < timedelta(seconds=s.code_resend_cooldown_seconds):
            db.commit()
            return None
    recent = db.scalar(select(func.count()).select_from(Code).where(
        Code.user_id == user.id, Code.created_at > func.now() - timedelta(hours=1))) or 0
    if recent >= s.max_codes_per_hour:
        db.rollback()
        raise TooManyCodes()
    db.execute(delete(Code).where(Code.created_at < func.now() - timedelta(hours=24)))
    db.execute(update(Code).where(Code.user_id == user.id, Code.purpose == purpose, Code.used_at.is_(None))
               .values(used_at=func.now()))
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(Code(user_id=user.id, email=user.email, purpose=purpose, code_hash=_hash(purpose, user.id, code),
                attempts_left=MAX_ATTEMPTS, expires_at=func.clock_timestamp() + timedelta(minutes=s.code_ttl_minutes),
                created_at=func.clock_timestamp()))
    db.commit()
    return code


def verify(db: Session, user_id, purpose: str, code: str) -> bool:
    """При успех маркира кода като използван, но НЕ commit-ва (извикващият записва заедно с действието).
    При грешка намалява опитите и commit-ва веднага."""
    row = _latest(db, user_id, purpose)
    if row is None:
        db.commit()
        return False
    last, now = row
    if last.used_at is not None or last.attempts_left <= 0 or last.expires_at <= now:
        db.commit()
        return False
    if not hmac.compare_digest(last.code_hash, _hash(purpose, user_id, code)):
        last.attempts_left -= 1
        db.commit()
        return False
    last.used_at = now
    db.flush()
    return True


def awaiting(db: Session, user_id, purpose: str) -> bool:
    """Има ли започнат и незавършен поток (за повторно изпращане)."""
    row = _latest(db, user_id, purpose)
    return row is not None and row[0].used_at is None
