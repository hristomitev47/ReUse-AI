from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import account, codes, email_service
from ..cache import DASHBOARD, PUBLIC_STATS, cache
from ..db import get_db
from ..deps import get_current_user
from ..models import User, UserSettings
from ..ratelimit import user_limit
from ..schemas import DeleteAccountIn, ProfileOut, ProfileUpdate, SettingsOut, SettingsUpdate
from ..security import verify_password
from ..serializers import profile_out
from .auth import send_code

router = APIRouter(prefix="/api", tags=["profile"])


# Всички маршрути работят само с current user — няма параметър за чужд user_id.
@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_out(db, user)


@router.put("/profile", response_model=ProfileOut, dependencies=[Depends(user_limit("profile", "rate_write_per_min", 60))])
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:  # null означава "без промяна"; "" изчиства bio
            setattr(user.profile, field, value)  # само whitelist от ProfileUpdate; eco_level и пр. не са редактируеми тук
    user.profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    cache.invalidate(DASHBOARD)
    return profile_out(db, user)


@router.get("/settings", response_model=SettingsOut)
def get_settings_(user: User = Depends(get_current_user)):
    return user.settings if user.settings else SettingsOut(
        theme="warm_linen", auto_dark_in_evening=True, larger_text=False, notify_hub_activity=True,
        notify_new_ideas=True, profile_public=True, show_city_in_posts=True,
    )


@router.put("/settings", response_model=SettingsOut, dependencies=[Depends(user_limit("profile", "rate_write_per_min", 60))])
def update_settings(body: SettingsUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.settings is None:
        user.settings = UserSettings()
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(user.settings, field, value)
    user.settings.updated_at = datetime.now(timezone.utc)
    db.commit()
    return user.settings


# ---------------------------------------------------------------- изтриване на профила (GDPR)
_delete_limit = [Depends(user_limit("delete-account", "rate_verify_per_min", 15 * 60))]


@router.post("/profile/me/delete-code", dependencies=_delete_limit)
def delete_code(tasks: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Алтернатива на паролата: код на имейла на профила."""
    send_code(db, tasks, user, "delete_account")
    return {"sent": True}


@router.delete("/profile/me", dependencies=_delete_limit)
def delete_me(body: DeleteAccountIn, tasks: BackgroundTasks, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    if user.role == "admin":
        raise HTTPException(status_code=400, detail="Администраторски профил не може да се изтрие оттук.")
    if body.password:
        confirmed = verify_password(body.password, user.password_hash)
    elif body.code:
        confirmed = codes.verify(db, user.id, "delete_account", body.code)
    else:
        raise HTTPException(status_code=422, detail="Въведи паролата си или кода от имейла.")
    if not confirmed:
        # 403, а не 401: сесията е валидна, само потвърждението е грешно.
        raise HTTPException(status_code=403, detail="Грешна парола или код.")
    email = user.email
    try:
        account.delete_account(db, user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Профилът има модераторски записи. Пиши на поддръжката.")
    cache.invalidate(DASHBOARD, PUBLIC_STATS)
    tasks.add_task(email_service.dispatch, email_service.account_deleted_mail(email))
    return {"deleted": True}
