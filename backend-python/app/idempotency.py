"""Защита от двойно изпращане (Idempotency-Key). Същият модел е подходящ и за бъдещи плащания/абонаменти.

1. claim()    — атомарно заема (user, endpoint, key). Повторна заявка получава 409, докато първата се обработва,
                или резултата ѝ, ако е приключила.
2. complete() — записва id на създадения ресурс в СЪЩАТА транзакция като него.
3. release()  — при грешка освобождава ключа, за да може да се опита пак.
Без заглавка може да се ползва кратък прозорец по хеш на съдържанието (auto_window).
"""
import hashlib
import hmac
import uuid
from dataclasses import dataclass
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import IdempotencyKey

KEY_PATTERN = r"^[A-Za-z0-9_-]{8,128}$"
_KEEP = timedelta(hours=24)
_STALE_PENDING = timedelta(minutes=2)  # по-дълго от най-дългата обработка


@dataclass(frozen=True)
class Claim:
    user_id: uuid.UUID
    endpoint: str
    key: str
    replay_id: uuid.UUID | None = None

    def where(self):
        return (IdempotencyKey.user_id == self.user_id, IdempotencyKey.endpoint == self.endpoint, IdempotencyKey.idem_key == self.key)


def fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def claim(db: Session, user_id: uuid.UUID, endpoint: str, header_key: str | None, request_hash: str,
          auto_window: int | None = None) -> Claim | None:
    if header_key is None and auto_window is None:
        return None
    key = header_key if header_key is not None else f"auto:{request_hash}"
    ttl = _KEEP if header_key is not None else timedelta(seconds=auto_window)
    c = Claim(user_id, endpoint, key)

    db.execute(delete(IdempotencyKey).where(IdempotencyKey.created_at < func.now() - _KEEP))
    db.execute(delete(IdempotencyKey).where(
        *c.where(),
        or_(
            IdempotencyKey.created_at < func.now() - ttl,
            IdempotencyKey.resource_id.is_(None) & (IdempotencyKey.created_at < func.now() - _STALE_PENDING),
        ),
    ))
    inserted = db.execute(
        insert(IdempotencyKey)
        .values(user_id=user_id, endpoint=endpoint, idem_key=key, request_hash=request_hash)
        .on_conflict_do_nothing()
        .returning(IdempotencyKey.idem_key)
    ).first()
    if inserted:
        db.commit()
        return c

    row = db.execute(select(IdempotencyKey.request_hash, IdempotencyKey.resource_id).where(*c.where())).one_or_none()
    db.commit()
    if row is not None and not hmac.compare_digest(row.request_hash, request_hash):
        raise HTTPException(status_code=422, detail="Този Idempotency-Key вече е използван за друга заявка.")
    if row is None or row.resource_id is None:
        raise HTTPException(status_code=409, detail="Заявката вече се обработва. Изчакай малко.", headers={"Retry-After": "3"})
    return Claim(user_id, endpoint, key, replay_id=row.resource_id)


def complete(db: Session, c: Claim | None, resource_id: uuid.UUID) -> None:
    """Не commit-ва — извикващият записва ресурса и ключа заедно."""
    if c:
        db.execute(update(IdempotencyKey).where(*c.where()).values(resource_id=resource_id))


def release(db: Session, c: Claim | None) -> None:
    db.rollback()
    if c:
        db.execute(delete(IdempotencyKey).where(*c.where(), IdempotencyKey.resource_id.is_(None)))
        db.commit()
