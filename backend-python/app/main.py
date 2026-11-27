import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .init_db import init_db
from .routers import admin, auth, hub, profile, scans

log = logging.getLogger("reuse_ai")
settings = get_settings()  # спира със ясно съобщение, ако JWT_SECRET липсва


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()  # схема + начални данни (идемпотентно)
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    if not settings.ai_key:
        log.warning("AI зрението НЕ е настроено (липсва API ключ) — /api/scans/analyze ще връща 503.")
    yield


app = FastAPI(title="ReUse AI API", version="0.2.0", lifespan=lifespan)

# Мобилното приложение не е браузър (няма CORS); списъкът важи за уеб клиенти.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_origin_regex=r"^(file://|null)$",  # Electron зарежда от file://
    allow_methods=["GET", "POST", "PUT", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    # Не връщаме въведената стойност (напр. паролата) в отговора.
    errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Невалидни данни.", "errors": errors})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("Необработена грешка", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Вътрешна грешка. Опитай отново по-късно."})


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_configured": bool(settings.ai_key)}


app.mount("/uploads", StaticFiles(directory=str(settings.upload_path), check_dir=False), name="uploads")
for r in (auth.router, scans.router, hub.router, profile.router, admin.router):
    app.include_router(r)
