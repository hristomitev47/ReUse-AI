import csv
import io
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.orm import Session, contains_eager, joinedload, selectinload

from .. import crypto, photos, quota
from ..cache import DASHBOARD, PUBLIC_CONFIG, SYSTEM_SETTINGS, cache
from ..config import get_settings
from ..db import get_db
from ..deps import require_admin
from ..models import (
    AdminApplication, AdminModerationLog, AiIdea, AiUsageLog, DisposalGuideline, EmailVerificationCode, HubComment,
    HubPost, HubPostLike, Profile, ScannedItem, SystemSetting, User, UserSettings,
)
from ..pagination import PageParams, page_dict, page_params
from ..sanitize import clean_text, like_pattern
from ..schemas import AdminPostPatch, AdminUserPatch, ApplicationPatch, SystemSettingsUpdate

# Всички маршрути тук изискват администратор.
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

SETTING_KEYS = ("item_categories", "safety_rules", "cities")


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def _log(db: Session, admin: User, action: str, *, post=None, user=None, reason=None):
    db.add(AdminModerationLog(admin_id=admin.id, action=action, target_post_id=post, target_user_id=user, reason=reason))


def _build_dashboard(db: Session) -> dict:
    week = datetime.now(timezone.utc) - timedelta(days=7)

    def count(model, *where):
        return select(func.count()).select_from(model).where(*where).scalar_subquery()

    # Всички KPI с ЕДНА заявка.
    kpis = db.execute(select(
        count(User).label("users"),
        count(Profile).label("profiles"),
        count(ScannedItem).label("scans"),
        count(AiIdea).label("ideas"),
        count(HubPost).label("hub_posts"),
        count(HubPost, HubPost.status == "pending").label("pending_posts"),
        count(User, User.created_at >= week).label("new_users_7d"),
        count(ScannedItem, ScannedItem.created_at >= week).label("new_scans_7d"),
        count(AdminApplication, AdminApplication.status == "new").label("new_applications"),
    )).one()
    top = db.execute(
        select(ScannedItem.category, func.count()).group_by(ScannedItem.category).order_by(func.count().desc()).limit(6)
    ).all()
    cities = db.execute(
        select(Profile.city, func.count()).join(User, User.id == Profile.user_id)
        .where(User.status == "active", Profile.city != "").group_by(Profile.city).order_by(func.count().desc()).limit(8)
    ).all()
    return {
        **kpis._asdict(),
        "top_categories": [{"category": c, "count": n} for c, n in top],
        "active_cities": [{"city": c, "count": n} for c, n in cities],
        "ai_usage": quota.usage_summary(db),
    }


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return cache.get_or_set(DASHBOARD, get_settings().cache_ttl_seconds, lambda: _build_dashboard(db))


@router.get("/users")
def list_users(q: str | None = None, paging: PageParams = Depends(page_params), db: Session = Depends(get_db)):
    filters = []
    like = like_pattern(q) if q else None
    if like:  # имейлът е криптиран: търси се само ЦЕЛИЯТ адрес (blind index); име и град — частично
        matches = [col.ilike(like, escape="\\") for col in (Profile.display_name, Profile.city)]
        if "@" in q:
            matches.append(User.email_blind_index == crypto.blind_index(clean_text(q)[:254]))
        filters.append(or_(*matches))
    base = select(User).join(User.profile).where(*filters)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.options(contains_eager(User.profile)).order_by(User.created_at.desc(), User.id)
        .limit(paging.limit).offset(paging.offset)
    ).all()
    return page_dict([
        {
            "user_id": str(u.id), "email": u.email, "role": u.role, "status": u.status, "is_verified": u.is_verified,
            "email_verified": u.email_verified, "created_at": u.created_at, "last_login_at": u.last_login_at,
            "display_name": u.profile.display_name, "city": u.profile.city,
            "eco_level": u.profile.eco_level, "kg_saved": float(u.profile.kg_saved), "tools": list(u.profile.tools or []),
        }
        for u in rows
    ], total, paging)


@router.patch("/users/{user_id}")
def patch_user(user_id: uuid.UUID, body: AdminUserPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).options(joinedload(User.profile)).filter(User.id == user_id).one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Потребителят не е намерен.")
    if body.status == "suspended" and (user.id == admin.id or user.role == "admin"):
        raise HTTPException(status_code=400, detail="Не можеш да блокираш администратор.")
    if body.status is not None and body.status != user.status:
        _log(db, admin, "suspend_user" if body.status == "suspended" else "unsuspend_user", user=user.id, reason=body.reason)
        user.status = body.status
    if body.is_verified is not None and body.is_verified != user.is_verified:
        user.is_verified = body.is_verified
        _log(db, admin, "verify_user", user=user.id, reason=body.reason)
    if body.eco_level is not None and body.eco_level != user.profile.eco_level:
        user.profile.eco_level = body.eco_level
        _log(db, admin, "edit_user", user=user.id, reason=body.reason or f"eco_level={body.eco_level}")
    db.commit()
    cache.invalidate(DASHBOARD)
    return {"user_id": str(user.id), "status": user.status, "is_verified": user.is_verified, "eco_level": user.profile.eco_level}


@router.get("/hub-posts")
def admin_posts(status: str | None = None, paging: PageParams = Depends(page_params), db: Session = Depends(get_db)):
    filters = [HubPost.status == status] if status in ("pending", "approved", "featured", "removed") else []
    total = db.scalar(select(func.count()).select_from(HubPost).where(*filters)) or 0
    rows = db.scalars(
        select(HubPost).options(joinedload(HubPost.author).joinedload(User.profile), joinedload(HubPost.idea).joinedload(AiIdea.scan))
        .where(*filters).order_by(HubPost.created_at.desc(), HubPost.id).limit(paging.limit).offset(paging.offset)
    ).unique().all()
    return page_dict([
        {
            "id": str(p.id), "status": p.status, "category": p.category, "caption": p.caption,
            "author_name": p.author.profile.display_name, "author_city": p.author.profile.city,
            "idea_title": p.idea.title, "idea_kind": p.idea.kind, "difficulty": p.idea.difficulty,
            "est_minutes": p.idea.est_minutes, "item_title": p.idea.scan.title,
            "photo_url": p.idea.scan.public_photo_url or p.idea.scan.photo_url,
            "likes_count": p.likes_count, "comments_count": p.comments_count, "created_at": p.created_at,
        }
        for p in rows
    ], total, paging)


@router.patch("/hub-posts/{post_id}")
def patch_post(post_id: uuid.UUID, body: AdminPostPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    post = db.get(HubPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Публикацията не е намерена.")
    new_status = {"approve": "approved", "feature": "featured", "remove": "removed", "restore": "approved"}[body.action]
    post.status = new_status
    _log(db, admin, body.action, post=post.id, reason=body.reason)
    db.flush()
    photos.sync_public_copy(db, post.idea.scan)  # публично копие само докато е одобрена
    db.commit()
    cache.invalidate(DASHBOARD)
    return {"id": str(post.id), "status": post.status}


@router.get("/scans")
def admin_scans(paging: PageParams = Depends(page_params), db: Session = Depends(get_db)):
    total = _count(db, ScannedItem)
    rows = db.scalars(
        select(ScannedItem).options(joinedload(ScannedItem.user).joinedload(User.profile), selectinload(ScannedItem.ideas))
        .order_by(ScannedItem.created_at.desc(), ScannedItem.id).limit(paging.limit).offset(paging.offset)
    ).unique().all()
    return page_dict([
        {
            "id": str(s.id), "title": s.title, "category": s.category, "materials": list(s.materials or []),
            "repairability": s.repairability, "safety_flags": list(s.safety_flags or []), "photo_url": s.photo_url,
            "ai_summary": s.ai_summary, "disposal_tip": s.disposal_tip, "ai_model": s.ai_model, "created_at": s.created_at,
            "user_name": s.user.profile.display_name, "user_city": s.user.profile.city,
            "ideas": [{"kind": i.kind, "title": i.title, "difficulty": i.difficulty} for i in s.ideas],
        }
        for s in rows
    ], total, paging)


def _read_system_settings(db: Session) -> dict:
    values = {r.key: r.value for r in db.scalars(select(SystemSetting))}
    guidelines = db.scalars(select(DisposalGuideline).order_by(DisposalGuideline.city, DisposalGuideline.material)).all()
    return {
        **{k: values.get(k, []) for k in SETTING_KEYS},
        "disposal_guidelines": [{"city": g.city, "material": g.material, "guidance": g.guidance} for g in guidelines],
    }


@router.get("/settings")
def get_system_settings(db: Session = Depends(get_db)):
    return cache.get_or_set(SYSTEM_SETTINGS, get_settings().cache_ttl_seconds, lambda: _read_system_settings(db))


@router.put("/settings")
def put_system_settings(payload: SystemSettingsUpdate, db: Session = Depends(get_db)):
    changes = payload.model_dump(exclude_none=True)
    guidelines = changes.pop("disposal_guidelines", None)
    if guidelines is not None:  # целият справочник се заменя в една транзакция
        db.execute(delete(DisposalGuideline))
        db.add_all(DisposalGuideline(**g) for g in guidelines)
    for key, value in changes.items():  # само трите ключа от модела
        row = db.get(SystemSetting, key)
        if row:
            row.value = value
            row.updated_at = datetime.now(timezone.utc)
        else:
            db.add(SystemSetting(key=key, value=value))
    db.commit()
    cache.invalidate(SYSTEM_SETTINGS, PUBLIC_CONFIG)
    return get_system_settings(db)


@router.get("/db-status")
def db_status(db: Session = Depends(get_db)):
    models = [User, Profile, UserSettings, ScannedItem, AiIdea, HubPost, HubPostLike, HubComment, AdminModerationLog,
              SystemSetting, DisposalGuideline, AiUsageLog, EmailVerificationCode, AdminApplication]
    version = db.scalar(text("select version()"))
    return {
        "version": version,
        "tables": [{"table": m.__tablename__, "rows": _count(db, m)} for m in models],
    }


def _safe(v: Any) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s  # защита от CSV/Excel formula injection


@router.get("/export/csv")
def export_csv(db: Session = Depends(get_db)):
    users = db.execute(
        select(
            User.id, User.email, User.role, User.status, User.is_verified, User.created_at,
            Profile.display_name, Profile.city, Profile.eco_level, Profile.kg_saved, Profile.co2_saved_kg, Profile.eur_saved,
            select(func.count()).select_from(ScannedItem).where(ScannedItem.user_id == User.id).correlate(User).scalar_subquery().label("scans"),
            select(func.count()).select_from(HubPost).where(HubPost.author_id == User.id).correlate(User).scalar_subquery().label("posts"),
        ).join(Profile, Profile.user_id == User.id).order_by(User.created_at)
    ).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["user_id", "email", "role", "status", "is_verified", "created_at", "display_name", "city", "eco_level",
                "kg_saved", "co2_saved_kg", "eur_saved", "scans", "hub_posts"])
    for r in users:
        w.writerow([_safe(x) for x in r])
    w.writerow([])
    w.writerow(["hub_stats"])
    w.writerow(["status", "posts", "likes", "comments"])
    for status, n, likes, comments in db.execute(
        select(HubPost.status, func.count(), func.coalesce(func.sum(HubPost.likes_count), 0), func.coalesce(func.sum(HubPost.comments_count), 0)).group_by(HubPost.status)
    ):
        w.writerow([status, n, likes, comments])
    data = "﻿" + buf.getvalue()  # BOM — Excel чете правилно кирилицата
    return StreamingResponse(
        iter([data]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="reuse-ai-export.csv"'},
    )


# ---------------------------------------------------------------- кандидатури от публичния сайт
@router.get("/applications")
def list_applications(status: str | None = None, paging: PageParams = Depends(page_params), db: Session = Depends(get_db)):
    filters = [AdminApplication.status == status] if status in ("new", "reviewing", "approved", "rejected") else []
    total = db.scalar(select(func.count()).select_from(AdminApplication).where(*filters)) or 0
    rows = db.scalars(
        select(AdminApplication).where(*filters).order_by(AdminApplication.created_at.desc(), AdminApplication.id)
        .limit(paging.limit).offset(paging.offset)
    ).all()
    return page_dict([
        {
            "id": str(a.id), "full_name": a.full_name, "email": a.email, "city": a.city, "reason": a.reason,
            "experience": a.experience, "status": a.status, "created_at": a.created_at,
        }
        for a in rows
    ], total, paging)


def _application(db: Session, application_id: uuid.UUID) -> AdminApplication:
    row = db.get(AdminApplication, application_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Кандидатурата не е намерена.")
    return row


@router.patch("/applications/{application_id}")
def patch_application(application_id: uuid.UUID, body: ApplicationPatch, db: Session = Depends(get_db)):
    """Само статус. Одобрението НЕ дава права — роля се сменя отделно и съзнателно."""
    row = _application(db, application_id)
    row.status = body.status
    db.commit()
    cache.invalidate(DASHBOARD)
    return {"id": str(row.id), "status": row.status}


@router.delete("/applications/{application_id}")
def delete_application(application_id: uuid.UUID, db: Session = Depends(get_db)):
    """За искания по GDPR от кандидати без профил."""
    db.delete(_application(db, application_id))
    db.commit()
    cache.invalidate(DASHBOARD)
    return {"deleted": True}
