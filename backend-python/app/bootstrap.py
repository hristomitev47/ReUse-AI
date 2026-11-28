"""Администраторският акаунт ползва същия имейл, който изпраща кодовете (ADMIN_CONTACT_EMAIL)."""
import logging

from sqlalchemy import select

from . import crypto
from .config import get_settings
from .db import SessionLocal
from .models import Profile, User, UserSettings
from .security import hash_password

log = logging.getLogger("reuse_ai.bootstrap")
LEGACY_ADMIN_EMAIL = "admin@reuseai.bg"


def _by_email(db, email: str) -> User | None:
    return db.scalar(select(User).where(User.email_blind_index == crypto.blind_index(email)))


def ensure_admin() -> None:
    s = get_settings()
    target = s.admin_contact_email.strip().lower()
    with SessionLocal() as db:
        legacy = _by_email(db, LEGACY_ADMIN_EMAIL)
        if legacy and legacy.role == "admin" and target != LEGACY_ADMIN_EMAIL:
            if _by_email(db, target):
                log.warning("Вече има профил с %s — администраторският имейл не е сменен.", target)
            else:
                legacy.email = target  # паролата остава същата
                db.commit()
                log.warning("Администраторският имейл вече е %s (паролата не е променена).", target)
        password = s.admin_bootstrap_password.get_secret_value()
        if password and not db.scalar(select(User.id).where(User.role == "admin").limit(1)):
            if len(password) < 12:
                log.error("ADMIN_BOOTSTRAP_PASSWORD трябва да е поне 12 знака — администратор не е създаден.")
                return
            existing = _by_email(db, target)
            # Непотвърдена регистрация с адреса на администратора (някой друг я е започнал) не бива да блокира.
            if existing and existing.role == "user" and not existing.email_verified and existing.last_login_at is None:
                db.delete(existing)
                db.commit()
                existing = None
            if existing is None:
                admin = User(email=target, password_hash=hash_password(password), role="admin", email_verified=True)
                admin.profile = Profile(display_name="Администратор ReUse", city="", tools=[], skills=[])
                admin.settings = UserSettings()
                db.add(admin)
                db.commit()
                log.warning("Създаден е администратор %s. Махни ADMIN_BOOTSTRAP_PASSWORD от средата.", target)
