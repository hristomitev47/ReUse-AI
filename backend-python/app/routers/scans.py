import logging
import uuid

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import ai, crypto, idempotency, photos, quota
from ..cache import DASHBOARD, cache
from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..images import InvalidImage, image_for_ai, process_image
from ..models import AiIdea, DisposalGuideline, ScannedItem, SystemSetting, User
from ..pagination import Page, PageParams, page_dict, page_params
from ..ratelimit import ip_limit, too_many, user_limit
from ..schemas import ScanOut

log = logging.getLogger("reuse_ai.scans")
router = APIRouter(prefix="/api/scans", tags=["scans"])

_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp", "application/octet-stream")
_NOT_AN_IMAGE = "Позволени са само снимки JPEG, PNG или WebP."
_AUTO_DEDUPE_SECONDS = 30  # същата снимка без Idempotency-Key в този прозорец не се анализира (и плаща) пак


def _own_scan(db: Session, scan_id: uuid.UUID, user_id: uuid.UUID) -> ScannedItem | None:
    return db.scalar(
        select(ScannedItem).options(selectinload(ScannedItem.ideas))
        .where(ScannedItem.id == scan_id, ScannedItem.user_id == user_id)
    )


# Обикновена (не async) функция: AI извикването блокира, затова се изпълнява в нишка и не спира останалите заявки.
_ELECTRIC_STEP = "Не ремонтирай сам електрически уреди — занеси вещта на електротехник."


def _safety_rules(db: Session) -> dict[str, str]:
    row = db.get(SystemSetting, "safety_rules")
    return {r["id"]: r["text"] for r in (row.value if row else []) if r.get("enabled") and r.get("id") != "auto_review"}


@router.post("/analyze", response_model=ScanOut, dependencies=[
    Depends(ip_limit("scan", "rate_scan_per_min", 60)), Depends(user_limit("scan", "rate_scan_per_min", 60)),
])
def analyze(
    response: Response,
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(default=None, pattern=idempotency.KEY_PATTERN),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_settings()
    data = file.file.read(s.max_upload_bytes + 1)
    if len(data) > s.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"Снимката е по-голяма от {s.max_upload_bytes // (1024 * 1024)} MB.")
    if (file.content_type or "") not in _CONTENT_TYPES:
        raise HTTPException(status_code=415, detail=_NOT_AN_IMAGE)
    try:
        image, mime, ext = process_image(data)  # проверка + смаляване + без EXIF/GPS (и към AI отива чистата)
    except InvalidImage:
        raise HTTPException(status_code=415, detail=_NOT_AN_IMAGE)

    # Без ключ не се подправя резултат — ясна грешка + флаг.
    if not s.ai_key:
        return JSONResponse(
            status_code=503,
            content={"detail": {
                "ai_configured": False,
                "warning": "AI зрението не е настроено.",
                "message": "Администраторът трябва да добави API ключ (ANTHROPIC_API_KEY, OPENAI_API_KEY или GEMINI_API_KEY) в backend-python/.env и да рестартира бекенда.",
            }},
        )

    user_id = user.id
    claim = idempotency.claim(db, user_id, "scans.analyze", idempotency_key, idempotency.fingerprint(data), _AUTO_DEDUPE_SECONDS)
    if claim.replay_id:
        existing = _own_scan(db, claim.replay_id, user_id)
        if existing is None:
            raise HTTPException(status_code=409, detail="Тази заявка вече е обработена.")
        response.headers["Idempotent-Replayed"] = "true"
        return existing

    saved_file = None
    try:
        prof = user.profile
        tools, city = list(prof.tools or []), prof.city
        guidance_rows = db.scalars(select(DisposalGuideline).where(DisposalGuideline.city.in_(["*", city]))).all()
        guidance = " | ".join(f"{g.material}: {g.guidance}" for g in guidance_rows)
        rules = _safety_rules(db)

        try:
            usage_id = quota.reserve(db, user_id)  # commit -> връзката към базата се освобождава за времето на AI
        except quota.QuotaExceeded as e:
            raise too_many(e.retry_after, e.message)
        cache.invalidate(DASHBOARD)
        succeeded = False
        try:
            result = ai.analyze_image(*image_for_ai(data), tools, city, guidance, list(rules.values()))
            succeeded = True
        except ai.AINotConfigured as e:
            raise HTTPException(status_code=503, detail={"ai_configured": False, "warning": "AI зрението не е настроено.", "message": str(e)})
        except ai.AITimeout:
            raise HTTPException(status_code=504, detail="AI услугата не отговори навреме. Опитай отново.")
        except ai.AIFailure:
            raise HTTPException(status_code=502, detail="AI услугата не успя да анализира снимката. Опитай отново.")
        finally:
            quota.finish(db, usage_id, succeeded)
            cache.invalidate(DASHBOARD)

        # Налага се и от сървъра, не само чрез подсказката към AI.
        if "electric_block" in rules and result.category == "electronics":
            result.repair_steps = [ai.AIStep(text=_ELECTRIC_STEP)]
            if "Електрическа опасност" not in result.safety_flags:
                result.safety_flags = ["Електрическа опасност", *result.safety_flags]

        saved_file = photos.store_private(db, image, ext, user_id)  # криптирано (диск или SQL)

        item_id = uuid.uuid4()
        item = ScannedItem(
            id=item_id, user_id=user_id, photo_url=f"/api/scans/{item_id}/image", photo_file=saved_file, title=result.title,
            category=result.category, materials=result.materials, repairability=result.repairability,
            safety_flags=result.safety_flags, disposal_tip=result.disposal_tip or None,
            ai_summary=ai.summary_text(result) or None, ai_model=f"{s.ai_provider}:{s.ai_model}"[:80],
            recognition=ai.recognition(result),
        )
        if result.repair_steps:
            item.ideas.append(AiIdea(
                kind="repair", title=f"Ремонт: {result.title}"[:140], description=result.summary,
                steps=[{"n": i + 1, "text": st.text, "tool": st.tool} for i, st in enumerate(result.repair_steps)],
                required_tools=sorted({st.tool for st in result.repair_steps if st.tool}),
                difficulty="easy" if result.repairability >= 7 else "medium" if result.repairability >= 4 else "hard",
            ))
        for idea in result.upcycle_ideas:
            item.ideas.append(AiIdea(
                kind="upcycle", title=idea.title, description=idea.description, steps=[],
                required_tools=idea.required_tools, difficulty=idea.difficulty, est_minutes=idea.est_minutes,
            ))
        db.add(item)
        db.flush()
        idempotency.complete(db, claim, item.id)
        db.commit()
    except BaseException:
        db.rollback()
        if saved_file is not None and not saved_file.startswith("db:"):  # редът в media_blobs пада с rollback
            photos.delete_files(db, saved_file, None)
        idempotency.release(db, claim)  # за да може да се опита пак
        raise
    cache.invalidate(DASHBOARD)
    db.refresh(item)
    return item


_image_limits = [Depends(ip_limit("media", "rate_media_per_min", 60)), Depends(user_limit("media", "rate_media_per_min", 60))]


@router.get("/{scan_id}/image", dependencies=_image_limits)
@router.get("/{scan_id}/photo", include_in_schema=False, dependencies=_image_limits)  # адреси отпреди преименуването
def scan_photo(scan_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Декриптира в паметта. Само собственикът или администратор; за всички други снимката „не съществува“."""
    item = db.get(ScannedItem, scan_id)
    if item is None or item.photo_file is None or (item.user_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Снимката не е намерена.")
    try:
        data, mime = photos.read_private(db, item.photo_file)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Снимката не е намерена.")
    except crypto.CryptoError:
        log.error("Снимка %s не може да се декриптира (повредена или грешен ключ).", scan_id)
        raise HTTPException(status_code=500, detail="Снимката не може да се прочете.")
    return Response(content=data, media_type=mime)


@router.get("/my", response_model=Page[ScanOut])
def my_scans(paging: PageParams = Depends(page_params), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mine = ScannedItem.user_id == user.id
    total = db.scalar(select(func.count()).select_from(ScannedItem).where(mine)) or 0
    rows = db.scalars(
        select(ScannedItem).where(mine).options(selectinload(ScannedItem.ideas))
        .order_by(ScannedItem.created_at.desc(), ScannedItem.id).limit(paging.limit).offset(paging.offset)
    ).all()
    return page_dict(rows, total, paging)
