import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MediaBlob
from ..ratelimit import ip_limit

router = APIRouter(prefix="/api/media", tags=["media"])


@router.get("/{media_id}", dependencies=[Depends(ip_limit("media", "rate_media_per_min", 60))])
def public_image(media_id: uuid.UUID, db: Session = Depends(get_db)):
    """Само публичните копия на одобрени публикации. Частните не се издават оттук."""
    blob = db.get(MediaBlob, media_id)
    if blob is None or not blob.is_public:
        raise HTTPException(status_code=404, detail="Снимката не е намерена.")
    return Response(content=blob.data, media_type=blob.content_type)
