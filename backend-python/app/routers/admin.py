import csv
import io
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, joinedload, selectinload

from ..db import get_db
from ..deps import require_admin
from ..models import (
    AdminModerationLog, AiIdea, DisposalGuideline, HubComment, HubPost, Profile, ScannedItem, SystemSetting, User, UserSettings,
)
from ..models import HubPostLike
from ..schemas import AdminPostPatch, AdminUserPatch

# Всички маршрути тук изискват администратор.
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

SETTING_KEYS = {"item_categories", "safety_rules", "cities"}


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def _log(db: Session, admin: User, action: str, *, post=None, user=None, reason=None):
    db.add(AdminModerationLog(admin_id=admin.id, action=action, target_post_id=post, target_user_id=user, reason=reason))


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    week = datetime.now(timezone.utc) - timedelta(days=7)
    top = db.execute(
        select(ScannedItem.category, func.count().label("n")).group_by(ScannedItem.category).order_by(func.count().desc()).limit(6)
    ).all()
    cities = db.execute(
        select(Profile.city, func.count().label("n")).join(User, User.id == Profile.user_id)
        .where(User.status == "active").group_by(Profile.city).order_by(func.count().desc()).limit(8)
    ).all()
    return {
        "users": _count(db, User),
        "profiles": _count(db, Profile),
        "scans": _count(db, ScannedItem),
        "ideas": _count(db, AiIdea),
        "hub_posts": _count(db, HubPost),
        "pending_posts": db.scalar(select(func.count()).select_from(HubPost).where(HubPost.status == "pending")) or 0,
        "new_users_7d": db.scalar(select(func.count()).select_from(User).where(User.created_at >= week)) or 0,
        "new_scans_7d": db.scalar(select(func.count()).select_from(ScannedItem).where(ScannedItem.created_at >= week)) or 0,
        "top_categories": [{"category": c, "count": n} for c, n in top],
        "active_cities": [{"city": c, "count": n} for c, n in cities],
    }


@router.get("/users")
def list_users(q: str | None = None, limit: int = 100, offset: int = 0, db: Session = Depends(get_db)):
    stmt = select(User).options(joinedload(User.profile)).join(Profile, Profile.user_id == User.id)
    if q and q.strip():
        like = f"%{q.strip()[:60]}%"
        stmt = stmt.where(or_(User.email.ilike(like), Profile.display_name.ilike(like), Profile.city.ilike(like)))
    rows = db.scalars(stmt.order_by(User.created_at.desc()).limit(max(1, min(limit, 500))).offset(max(offset, 0))).unique().all()
    return [
        {
            "user_id": str(u.id), "email": u.email, "role": u.role, "status": u.status, "is_verified": u.is_verified,
            "created_at": u.created_at, "last_login_at": u.last_login_at,
            "display_name": u.profile.display_name, "city": u.profile.city, "neighborhood": u.profile.neighborhood,
            "eco_level": u.profile.eco_level, "kg_saved": float(u.profile.kg_saved), "tools": list(u.profile.tools or []),
        }
        for u in rows
    ]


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
    return {"user_id": str(user.id), "status": user.status, "is_verified": user.is_verified, "eco_level": user.profile.eco_level}


@router.get("/hub-posts")
def admin_posts(status: str | None = None, db: Session = Depends(get_db)):
    stmt = select(HubPost).options(
        joinedload(HubPost.author).joinedload(User.profile), joinedload(HubPost.idea).joinedload(AiIdea.scan)
    ).order_by(HubPost.created_at.desc()).limit(200)
    if status in ("pending", "approved", "featured", "removed"):
        stmt = stmt.where(HubPost.status == status)
    return [
        {
            "id": str(p.id), "status": p.status, "category": p.category, "caption": p.caption,
            "author_name": p.author.profile.display_name, "author_city": p.author.profile.city,
            "idea_title": p.idea.title, "idea_kind": p.idea.kind, "difficulty": p.idea.difficulty,
            "est_minutes": p.idea.est_minutes, "item_title": p.idea.scan.title, "photo_url": p.idea.scan.photo_url,
            "likes_count": p.likes_count, "comments_count": p.comments_count, "created_at": p.created_at,
        }
        for p in db.scalars(stmt).unique().all()
    ]


@router.patch("/hub-posts/{post_id}")
def patch_post(post_id: uuid.UUID, body: AdminPostPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    post = db.get(HubPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Публикацията не е намерена.")
    new_status = {"approve": "approved", "feature": "featured", "remove": "removed", "restore": "approved"}[body.action]
    post.status = new_status
    _log(db, admin, body.action, post=post.id, reason=body.reason)
    db.commit()
    return {"id": str(post.id), "status": post.status}


@router.get("/scans")
def admin_scans(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ScannedItem).options(joinedload(ScannedItem.user).joinedload(User.profile), selectinload(ScannedItem.ideas))
        .order_by(ScannedItem.created_at.desc()).limit(max(1, min(limit, 300)))
    ).unique().all()
    return [
        {
            "id": str(s.id), "title": s.title, "category": s.category, "materials": list(s.materials or []),
            "repairability": s.repairability, "safety_flags": list(s.safety_flags or []), "photo_url": s.photo_url,
            "ai_summary": s.ai_summary, "disposal_tip": s.disposal_tip, "ai_model": s.ai_model, "created_at": s.created_at,
            "user_name": s.user.profile.display_name, "user_city": s.user.profile.city,
            "ideas": [{"kind": i.kind, "title": i.title, "difficulty": i.difficulty} for i in s.ideas],
        }
        for s in rows
    ]


@router.get("/settings")
def get_system_settings(db: Session = Depends(get_db)):
    values = {r.key: r.value for r in db.scalars(select(SystemSetting))}
    guidelines = db.scalars(select(DisposalGuideline).order_by(DisposalGuideline.city, DisposalGuideline.material)).all()
    return {
        **{k: values.get(k, []) for k in SETTING_KEYS},
        "disposal_guidelines": [{"city": g.city, "material": g.material, "guidance": g.guidance} for g in guidelines],
    }


@router.put("/settings")
def put_system_settings(payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    unknown = set(payload) - SETTING_KEYS
    if unknown:
        raise HTTPException(status_code=422, detail=f"Непознати ключове: {', '.join(sorted(unknown))}")
    for key, value in payload.items():
        if not isinstance(value, list) or len(value) > 200:
            raise HTTPException(status_code=422, detail=f"'{key}' трябва да е списък (до 200 елемента).")
        if key == "cities" and not all(isinstance(v, str) and 0 < len(v) <= 80 for v in value):
            raise HTTPException(status_code=422, detail="Градовете трябва да са текст до 80 символа.")
        row = db.get(SystemSetting, key)
        if row:
            row.value = value
            row.updated_at = datetime.now(timezone.utc)
        else:
            db.add(SystemSetting(key=key, value=value))
    db.commit()
    return get_system_settings(db)


@router.get("/db-status")
def db_status(db: Session = Depends(get_db)):
    models = [User, Profile, UserSettings, ScannedItem, AiIdea, HubPost, HubPostLike, HubComment, AdminModerationLog, SystemSetting, DisposalGuideline]
    version = db.scalar(text("select version()"))
    return {
        "version": version,
        "tables": [{"table": m.__tablename__, "rows": _count(db, m)} for m in models],
    }


def _safe(v: Any) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s  # защита от CSV/Excel formula injection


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
