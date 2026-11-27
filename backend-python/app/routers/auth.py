from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import get_current_user
from ..models import Profile, User, UserSettings
from ..schemas import LoginIn, ProfileOut, RegisterIn, TokenOut
from ..security import RateLimiter, create_token, hash_password, verify_password
from ..serializers import profile_out

router = APIRouter(prefix="/api/auth", tags=["auth"])
limit_auth = RateLimiter(max_calls=15, per_seconds=60)


@router.post("/register", response_model=TokenOut, status_code=201, dependencies=[Depends(limit_auth)])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(status_code=409, detail="Вече има профил с този имейл.")
    user = User(email=email, password_hash=hash_password(body.password), role="user")
    user.profile = Profile(display_name=body.display_name, city=body.city, tools=body.tools, skills=[])
    user.settings = UserSettings()
    try:
        db.add(user)  # users + profiles + user_settings — една транзакция
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Вече има профил с този имейл.")
    db.refresh(user)
    return TokenOut(access_token=create_token(str(user.id), user.role), role=user.role, profile=profile_out(db, user))


@router.post("/login", response_model=TokenOut, dependencies=[Depends(limit_auth)])
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).options(joinedload(User.profile)).filter(func.lower(User.email) == body.email.lower()).one_or_none()
    ok = verify_password(body.password, user.password_hash if user else None)
    if not user or not ok:
        raise HTTPException(status_code=401, detail="Грешен имейл или парола.")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Акаунтът е блокиран.")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return TokenOut(access_token=create_token(str(user.id), user.role), role=user.role, profile=profile_out(db, user))


@router.get("/me", response_model=ProfileOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_out(db, user)
