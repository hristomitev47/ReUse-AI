from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import ProfileOut, ProfileUpdate, SettingsOut, SettingsUpdate
from ..serializers import profile_out

router = APIRouter(prefix="/api", tags=["profile"])


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_out(db, user)


@router.put("/profile", response_model=ProfileOut)
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user.profile, field, value)  # само whitelist от ProfileUpdate; eco_level и пр. не са редактируеми тук
    user.profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    return profile_out(db, user)


@router.get("/settings", response_model=SettingsOut)
def get_settings_(user: User = Depends(get_current_user)):
    return user.settings if user.settings else SettingsOut(
        theme="warm_linen", auto_dark_in_evening=True, larger_text=False, notify_hub_activity=True,
        notify_new_ideas=True, profile_public=True, show_city_in_posts=True,
    )


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from ..models import UserSettings

    if user.settings is None:
        user.settings = UserSettings()
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(user.settings, field, value)
    user.settings.updated_at = datetime.now(timezone.utc)
    db.commit()
    return user.settings
