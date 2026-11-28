import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import get_settings
from .db import engine
from .init_db import init_db
from .middleware import BodyLimitMiddleware, SecurityHeadersMiddleware, security_headers
from .ratelimit import ip_limit
from .routers import admin, auth, hub, media, profile, public, scans

log = logging.getLogger("reuse_ai")
settings = get_settings()  # спира със ясно съобщение, ако JWT_SECRET липсва или е слаб
_dev = settings.app_env != "production"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(seed=_dev)  # схема (идемпотентно); демо данни само извън production
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    if not settings.ai_key:
        log.warning("AI зрението НЕ е настроено (липсва API ключ) — /api/scans/analyze ще връща 503.")
    if not settings.smtp_secret and not settings.brevo_api_key.get_secret_value():
        log.warning("SMTP_PASSWORD е празна — имейли не се изпращат; кодовете се изписват тук, в конзолата.")
    yield


app = FastAPI(
    title="ReUse AI API", version="0.3.0", lifespan=lifespan,
    docs_url="/docs" if _dev else None, redoc_url="/redoc" if _dev else None,
    openapi_url="/openapi.json" if _dev else None,
)

# Редът е важен: последно добавеният middleware е най-външният.
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1024)
# Мобилното приложение не е браузър (няма CORS); списъкът важи за уеб клиенти.
# Няма бисквитки (credentials) — достъпът е само с Bearer токен, затова CSRF не е приложим.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_origin_regex=settings.cors_regex,  # Electron (file://) + CORS_ORIGIN_PATTERNS
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    expose_headers=["Retry-After", "Idempotent-Replayed"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts_list, www_redirect=False)
app.add_middleware(SecurityHeadersMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    # Не връщаме въведената стойност (напр. паролата) в отговора.
    errors = [{"field": ".".join(str(p) for p in e["loc"][1:])[:100], "message": e["msg"]} for e in exc.errors()[:20]]
    return JSONResponse(status_code=422, content={"detail": "Невалидни данни.", "errors": errors})


@app.exception_handler(OperationalError)
async def database_unavailable(request: Request, exc: OperationalError):
    log.error("Проблем с базата: %s", type(exc.orig).__name__)
    return JSONResponse(status_code=503, content={"detail": "Базата данни не отговаря. Опитай отново след малко."},
                        headers={"Retry-After": "5"})


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Необработена грешка", exc_info=exc)
    # Този отговор заобикаля middleware веригата, затова заглавките се добавят тук.
    return JSONResponse(status_code=500, content={"detail": "Вътрешна грешка. Опитай отново по-късно."},
                        headers=security_headers(request.url.path))


@app.get("/health", dependencies=[Depends(ip_limit("health", "rate_media_per_min", 60))])
def health_with_database():
    """За Render и мониторинг: 200 само ако и базата отговаря."""
    try:
        with engine.connect() as con:
            con.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "database unavailable"})
    return {"status": "ok", "database": "ok"}


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_configured": bool(settings.ai_key)}


class PublicUploads(StaticFiles):
    """Папката private/ (криптираните снимки) не се сервира оттук."""

    def lookup_path(self, path: str):
        parts = path.replace("\\", "/").lower().split("/")
        if any(part.startswith("private") for part in parts):
            return "", None
        return super().lookup_path(path)


app.mount("/uploads", PublicUploads(directory=str(settings.upload_path), check_dir=False), name="uploads")
for r in (auth.router, scans.router, hub.router, profile.router, admin.router, public.router, media.router):
    app.include_router(r)
