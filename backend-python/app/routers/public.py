"""Крайни точки за публичния сайт — без вход. Само обобщени числа и приемане на кандидатури."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import crypto, email_service, turnstile
from ..cache import DASHBOARD, PUBLIC_CONFIG, PUBLIC_STATS, cache
from ..config import get_settings
from ..db import get_db
from ..models import AdminApplication, HubPost, Profile, ScannedItem, SystemSetting, User
from ..ratelimit import client_ip, ip_limit, limiter, too_many
from ..schemas import AdminRequestIn, EmailOnlyIn

router = APIRouter(prefix="/api/public", tags=["public"])
_DAY = 24 * 60 * 60


def _stats(db: Session) -> dict:
    row = db.execute(select(
        select(func.count()).select_from(ScannedItem).scalar_subquery().label("items_scanned"),
        select(func.coalesce(func.sum(Profile.co2_saved_kg), 0)).scalar_subquery().label("co2_saved_kg"),
        select(func.count()).select_from(HubPost).where(HubPost.status.in_(["approved", "featured"]))
        .scalar_subquery().label("hub_ideas"),
    )).one()
    return {"items_scanned": row.items_scanned, "co2_saved_kg": round(float(row.co2_saved_kg), 1), "hub_ideas": row.hub_ideas}


@router.get("/stats", dependencies=[Depends(ip_limit("public", "rate_public_per_min", 60))])
def stats(db: Session = Depends(get_db)):
    """Само суми за цялата платформа — без имена, имейли, градове или идентификатори."""
    return cache.get_or_set(PUBLIC_STATS, 60, lambda: _stats(db))


def _config(db: Session) -> dict:
    values = {r.key: r.value for r in db.scalars(select(SystemSetting))}
    return {"cities": values.get("cities", []), "categories": values.get("item_categories", [])}


@router.get("/config", dependencies=[Depends(ip_limit("public", "rate_public_per_min", 60))])
def config(db: Session = Depends(get_db)):
    """Градове и имена на категории от админ панела (нужни и преди вход, при регистрация)."""
    return cache.get_or_set(PUBLIC_CONFIG, get_settings().cache_ttl_seconds, lambda: _config(db))


@router.post("/admin-request", status_code=201,
             dependencies=[Depends(ip_limit("admin-request", "rate_admin_request_per_hour", 3600))])
def admin_request(body: AdminRequestIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    turnstile.require_human(body.turnstile_token, client_ip(request))
    email = body.email.lower()
    since = datetime.now(timezone.utc) - timedelta(days=1)
    recent = db.scalars(select(AdminApplication).where(
        AdminApplication.email_blind_index == crypto.blind_index(email), AdminApplication.created_at > since)).all()
    if any(a.reason == body.reason for a in recent):  # сравнение след декриптиране (nonce-ът е различен всеки път)
        return {"received": True}  # двойно изпращане — без втори запис и втори имейл
    if len(recent) >= 3:
        raise too_many(_DAY, "Вече получихме кандидатурите ти. Опитай отново утре.")
    application = AdminApplication(full_name=body.full_name, email=email, city=body.city, reason=body.reason,
                                   experience=body.experience)
    db.add(application)
    db.commit()
    cache.invalidate(DASHBOARD)
    # Записът в SQL е гарантиран; имейлът е известие. Дневен таван, за да не се залее пощата на проекта.
    if limiter.acquire("admin-mail", "all", get_settings().max_admin_request_emails_per_day, _DAY) is None:
        tasks.add_task(email_service.dispatch, email_service.admin_application_mail(application))
    return {"received": True}


@router.post("/unsubscribe-request", dependencies=[Depends(ip_limit("unsubscribe-request", "rate_admin_request_per_hour", 3600))])
def unsubscribe_request(body: EmailOnlyIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Отписване по имейл без вход: пращаме подписан линк НА СЪЩИЯ адрес (никой не може да отпише чужд)."""
    email = body.email.lower()
    user_id = db.scalar(select(User.id).where(User.email_blind_index == crypto.blind_index(email), User.email_marketing_opt_in.is_(True)))
    if user_id and limiter.acquire("unsubscribe-mail", email, 1, 600) is None:
        tasks.add_task(email_service.dispatch, email_service.unsubscribe_link_mail(user_id, email))
    return {"requested": True}  # еднакъв отговор, независимо дали адресът съществува
