import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from .. import codes, crypto, email_service, unsubscribe
from ..cache import DASHBOARD, cache
from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user, get_optional_user
from ..models import EmailVerificationCode, Profile, ScannedItem, User, UserSettings
from ..ratelimit import ip_limit, limiter, too_many
from ..schemas import (
    CodeSentOut, LoginIn, ProfileOut, RegisterIn, ResendIn, TokenOut, UnsubscribeIn, VerifyIn,
)
from ..security import create_token, hash_password, verify_password
from ..serializers import profile_out

router = APIRouter(prefix="/api/auth", tags=["auth"])
_FAILURES = "login-fail:email"
_FAILURE_WINDOW = 15 * 60
_CODE_SENT = "code-sent:email"
_BAD_CODE = "Грешен или изтекъл код."
_verify_limit = [Depends(ip_limit("verify", "rate_verify_per_min", 60))]
_STALE_REGISTRATION = timedelta(minutes=30)


def send_code(db: Session, tasks: BackgroundTasks, user: User, purpose: str) -> None:
    """Издава код и го изпраща след отговора."""
    try:
        code = codes.issue(db, user, purpose)
    except codes.TooManyCodes as e:
        raise too_many(e.retry_after, "Изпратихме твърде много кодове. Опитай по-късно.")
    if code:
        limiter.acquire(_CODE_SENT, user.email, 1, get_settings().code_resend_cooldown_seconds)
        tasks.add_task(email_service.dispatch, email_service.code_mail(user.email, purpose, code))


def _code_sent(email: str) -> CodeSentOut:
    return CodeSentOut(email=email, resend_after_seconds=get_settings().code_resend_cooldown_seconds)


def _user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).options(joinedload(User.profile)).filter(User.email_blind_index == crypto.blind_index(email)).one_or_none()


def _token_for(db: Session, user: User) -> TokenOut:
    return TokenOut(access_token=create_token(str(user.id), user.role), role=user.role, profile=profile_out(db, user))


def _abandoned(db: Session, user: User) -> bool:
    """Недовършена регистрация отпреди повече от 30 минути (никога потвърдена, никога ползвана).
    Заварени акаунти (без register код) НЕ са такива."""
    if user.email_verified or user.last_login_at is not None:
        return False
    started = db.scalar(select(func.max(EmailVerificationCode.created_at)).where(
        EmailVerificationCode.user_id == user.id, EmailVerificationCode.purpose == "register"))
    if started is None or started > datetime.now(timezone.utc) - _STALE_REGISTRATION:
        return False
    return db.scalar(select(ScannedItem.id).where(ScannedItem.user_id == user.id).limit(1)) is None


@router.post("/register", response_model=CodeSentOut, status_code=201,
             dependencies=[Depends(ip_limit("register", "rate_register_per_10min", 600))])
def register(body: RegisterIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    email = body.email.lower()
    taken = HTTPException(status_code=409, detail="Вече има профил с този имейл.")
    existing = _user_by_email(db, email)
    if existing:
        if not _abandoned(db, existing):
            raise taken
        db.delete(existing)  # чужд имейл не може да бъде "запазен" завинаги без потвърждение
        db.flush()
    user = User(email=email, password_hash=hash_password(body.password), role="user",
                email_marketing_opt_in=body.email_marketing_opt_in)
    user.profile = Profile(display_name=body.display_name, city=body.city, tools=body.tools, skills=[])
    user.settings = UserSettings()
    try:
        db.add(user)  # users + profiles + user_settings — една транзакция
        db.commit()
    except IntegrityError:
        db.rollback()  # uq_users_email: паралелна регистрация със същия имейл
        raise taken
    cache.invalidate(DASHBOARD)
    send_code(db, tasks, user, "register")
    return _code_sent(email)  # БЕЗ токен, докато имейлът не е потвърден


@router.post("/login", dependencies=[Depends(ip_limit("login", "rate_login_per_min", 60))],
             response_model=CodeSentOut | TokenOut)
def login(body: LoginIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    s = get_settings()
    email = body.email.lower()
    # Лимит на грешните опити по имейл (и за несъществуващи — за да не издава кои съществуват).
    max_failures = s.rate_login_failures_per_15min
    retry = limiter.acquire(_FAILURES, email, max_failures, _FAILURE_WINDOW, record=False)
    if retry:
        raise too_many(retry, "Твърде много грешни опити. Опитай отново по-късно.")
    user = _user_by_email(db, email)
    ok = verify_password(body.password, user.password_hash if user else None)  # bcrypt и при липсващ имейл
    if not user or not ok:
        limiter.acquire(_FAILURES, email, max_failures, _FAILURE_WINDOW)
        raise HTTPException(status_code=401, detail="Грешен имейл или парола.")
    limiter.forget(_FAILURES, email)
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Акаунтът е блокиран.")
    if s.skip_admin_email_code and s.app_env == "development" and user.role == "admin":
        user.last_login_at = datetime.now(timezone.utc)
        db.commit()
        return _token_for(db, user)
    send_code(db, tasks, user, "login")
    return _code_sent(email)


def _verify(db: Session, body: VerifyIn, purpose: str) -> TokenOut:
    user = _user_by_email(db, body.email.lower())
    if user is None or not codes.verify(db, user.id, purpose, body.code):
        raise HTTPException(status_code=400, detail=_BAD_CODE)  # едно съобщение за всички случаи
    if user.status != "active":
        db.commit()  # кодът е изразходван
        raise HTTPException(status_code=403, detail="Акаунтът е блокиран.")
    user.email_verified = True  # получил е код на този адрес
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return _token_for(db, user)


@router.post("/verify-register", response_model=TokenOut, dependencies=_verify_limit)
def verify_register(body: VerifyIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    result = _verify(db, body, "register")
    if result.profile.email_marketing_opt_in:
        _welcome(tasks, result.profile.user_id, result.profile.email)
    return result


@router.post("/verify-login", response_model=TokenOut, dependencies=_verify_limit)
def verify_login(body: VerifyIn, db: Session = Depends(get_db)):
    return _verify(db, body, "login")


@router.post("/resend-code", response_model=CodeSentOut, dependencies=_verify_limit)
def resend_code(body: ResendIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    email = body.email.lower()
    cooldown = get_settings().code_resend_cooldown_seconds
    retry = limiter.acquire(_CODE_SENT, email, 1, cooldown)  # еднакво и за несъществуващи имейли
    if retry:
        raise too_many(retry, "Изчакай малко, преди да поискаш нов код.")
    user = _user_by_email(db, email)
    # Праща само ако вече има започнат поток — самият resend не създава вход без парола.
    if user and user.status == "active" and codes.awaiting(db, user.id, body.purpose):
        send_code(db, tasks, user, body.purpose)
    return _code_sent(email)


@router.get("/me", response_model=ProfileOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_out(db, user)


# ---------------------------------------------------------------- отписване
def _welcome(tasks: BackgroundTasks, user_id, email: str) -> None:
    tasks.add_task(email_service.dispatch, email_service.informational_mail(
        user_id, email, "ReUse AI: абонаментът за новини е включен", "Здравей от Майстор Ежко!",
        ["Включи информационните имейли на ReUse AI. Можеш да ги спреш по всяко време."]))


def _set_opt_in(db: Session, user: User, value: bool) -> None:
    user.email_marketing_opt_in = value
    user.unsubscribed_at = None if value else datetime.now(timezone.utc)
    db.commit()


def _unsubscribe_by_token(db: Session, token: str) -> None:
    user_id = unsubscribe.read_token(token)
    if user_id is None:
        raise HTTPException(status_code=400, detail="Невалиден линк за отписване.")
    user = db.get(User, user_id)
    if user is not None:  # изтрит профил -> също успех (няма какво да се изпраща)
        _set_opt_in(db, user, False)


_PAGE = ('<!doctype html><html lang="bg"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
         '<title>ReUse AI</title></head><body style="font-family:sans-serif;background:#F5F6F0;color:#1F2922;'
         'text-align:center;padding:48px 16px"><h1 style="color:#3B6E52">{title}</h1><p>{text}</p></body></html>')


@router.get("/unsubscribe", response_class=HTMLResponse, dependencies=_verify_limit)
def unsubscribe_link(token: str = Query(max_length=200), db: Session = Depends(get_db)):
    """Линкът от имейла. Само отписва (никога не абонира), затова е безопасно да е GET."""
    status, title, text = 200, "Отписан/а си", "Няма да получаваш информационни имейли. Кодовете за вход остават."
    try:
        _unsubscribe_by_token(db, token)
    except HTTPException as e:
        status, title, text = e.status_code, "Нещо не се получи", e.detail
    # Само константни низове влизат в страницата — нищо от заявката не се отразява.
    return HTMLResponse(_PAGE.replace("{title}", title).replace("{text}", text), status_code=status,
                        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})


async def _raw_body(request: Request) -> bytes:
    return await request.body()


@router.post("/unsubscribe", dependencies=_verify_limit)
def unsubscribe_post(
    tasks: BackgroundTasks,
    token: str | None = Query(default=None, max_length=200),
    raw: bytes = Depends(_raw_body),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """С подписан токен (вкл. one-click от пощенския клиент) ИЛИ с вход: превключвателят в настройките."""
    body = UnsubscribeIn()
    if raw.lstrip().startswith(b"{"):  # one-click праща form данни, тях не ги четем
        try:
            body = UnsubscribeIn.model_validate(json.loads(raw))
        except (ValueError, ValidationError, RecursionError):
            raise HTTPException(status_code=422, detail="Невалидни данни.")
    supplied = token or body.token
    if supplied:
        _unsubscribe_by_token(db, supplied)
        return {"email_marketing_opt_in": False}
    if user is None:
        raise HTTPException(status_code=401, detail="Нужен е вход или линк за отписване.")
    changed = user.email_marketing_opt_in != body.opt_in
    _set_opt_in(db, user, body.opt_in)
    if changed and body.opt_in:
        _welcome(tasks, user.id, user.email)
    return {"email_marketing_opt_in": body.opt_in}
