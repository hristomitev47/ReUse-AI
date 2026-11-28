import uuid

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from .db import get_db
from .models import User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    unauthorized = HTTPException(status_code=401, detail="Невалидна или изтекла сесия.", headers={"WWW-Authenticate": "Bearer"})
    if creds is None:
        raise unauthorized
    try:
        payload = decode_token(creds.credentials)
        uid = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise unauthorized
    user = db.query(User).options(joinedload(User.profile)).filter(User.id == uid).one_or_none()
    if user is None or user.status == "deleted":
        raise unauthorized
    if user.status == "suspended":
        raise HTTPException(status_code=403, detail="Акаунтът е блокиран.")
    return user


def get_optional_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User | None:
    """За крайни точки, които работят и с имейл токен, и с вход. Невалиден Bearer токен пак е 401."""
    return None if creds is None else get_current_user(creds, db)


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Ролята се чете от БАЗАТА, не от токена — промяната важи веднага."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Нужни са администраторски права.")
    return user
