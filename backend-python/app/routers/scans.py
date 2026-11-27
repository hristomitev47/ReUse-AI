import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import ai
from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import AiIdea, DisposalGuideline, ScannedItem, User
from ..schemas import ScanOut
from ..security import RateLimiter

router = APIRouter(prefix="/api/scans", tags=["scans"])
limit_analyze = RateLimiter(max_calls=10, per_seconds=60)

# Проверка по "магически байтове" — не се доверяваме само на Content-Type.
_SIGNATURES = [
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
]


def sniff_image(data: bytes) -> tuple[str, str] | None:
    for sig, mime, ext in _SIGNATURES:
        if data.startswith(sig):
            return mime, ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


@router.post("/analyze", response_model=ScanOut, dependencies=[Depends(limit_analyze)])
async def analyze(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = get_settings()
    data = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Снимката е по-голяма от {s.max_upload_mb} MB.")
    kind = sniff_image(data)
    if kind is None or (file.content_type or "") not in ("image/jpeg", "image/png", "image/webp", "application/octet-stream"):
        raise HTTPException(status_code=415, detail="Позволени са само снимки JPEG, PNG или WebP.")
    mime, ext = kind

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

    prof = user.profile
    guidance_rows = db.scalars(
        select(DisposalGuideline).where(DisposalGuideline.city.in_(["*", prof.city]))
    ).all()
    guidance = " | ".join(f"{g.material}: {g.guidance}" for g in guidance_rows)
    try:
        result = ai.analyze_image(data, mime, list(prof.tools or []), prof.city, guidance)
    except ai.AINotConfigured as e:
        raise HTTPException(status_code=503, detail={"ai_configured": False, "warning": "AI зрението не е настроено.", "message": str(e)})
    except ai.AIFailure:
        raise HTTPException(status_code=502, detail="AI услугата не успя да анализира снимката. Опитай отново.")

    path = s.upload_path
    path.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (path / name).write_bytes(data)

    item = ScannedItem(
        user_id=user.id, photo_url=f"/uploads/{name}", title=result.title, category=result.category,
        materials=result.materials, repairability=result.repairability, safety_flags=result.safety_flags,
        disposal_tip=result.disposal_tip or None, ai_summary=result.summary or None, ai_model=f"{s.ai_provider}:{s.ai_model}",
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
    db.commit()
    db.refresh(item)
    return item


@router.get("/my", response_model=list[ScanOut])
def my_scans(limit: int = 30, offset: int = 0, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    rows = db.scalars(
        select(ScannedItem).where(ScannedItem.user_id == user.id)
        .options(selectinload(ScannedItem.ideas)).order_by(ScannedItem.created_at.desc()).limit(limit).offset(max(offset, 0))
    ).all()
    return rows
