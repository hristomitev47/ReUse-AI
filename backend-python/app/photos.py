"""Снимки на диска.

uploads/private/<име>.<jpg|webp>.enc  — всяко сканиране, криптирано; чете се само през /api/scans/{id}/photo.
uploads/<име>.<jpg|webp>              — публично копие САМО докато публикацията в Хъба е одобрена/избрана.
"""
import logging
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import crypto
from .config import get_settings
from .models import AiIdea, HubPost, ScannedItem

log = logging.getLogger("reuse_ai.photos")
PRIVATE = "private"
MIME = {"jpg": "image/jpeg", "webp": "image/webp"}
PUBLIC_STATUSES = ("approved", "featured")


def private_path(photo_file: str) -> Path:
    return get_settings().upload_path / PRIVATE / Path(photo_file).name


def store_private(data: bytes, ext: str) -> str:
    """Връща името на криптирания файл."""
    name = f"{uuid.uuid4().hex}.{ext}.enc"
    path = private_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(crypto.encrypt_file(data, name))
    return name


def read_private(photo_file: str) -> tuple[bytes, str]:
    path = private_path(photo_file)
    data = crypto.decrypt_file(path.read_bytes(), path.name)
    return data, MIME.get(path.name.split(".")[-2], "application/octet-stream")


def _public_path(url: str) -> Path | None:
    name = Path(url).name
    return get_settings().upload_path / name if url == f"/uploads/{name}" else None


def delete_files(photo_file: str | None, public_url: str | None) -> None:
    for path in (private_path(photo_file) if photo_file else None, _public_path(public_url) if public_url else None):
        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                log.error("Файлът не можа да бъде изтрит: %s", path.name)


def sync_public_copy(db: Session, scan: ScannedItem) -> None:
    """Създава или премахва публичното копие според статуса на публикациите. Не commit-ва."""
    shared = db.scalar(
        select(func.count()).select_from(HubPost).join(AiIdea, HubPost.ai_idea_id == AiIdea.id)
        .where(AiIdea.scanned_item_id == scan.id, HubPost.status.in_(PUBLIC_STATUSES))
    )
    if shared and not scan.public_photo_url and scan.photo_file:
        data, mime = read_private(scan.photo_file)
        name = f"{uuid.uuid4().hex}.{'webp' if mime == 'image/webp' else 'jpg'}"
        (get_settings().upload_path / name).write_bytes(data)
        scan.public_photo_url = f"/uploads/{name}"
    elif not shared and scan.public_photo_url:
        delete_files(None, scan.public_photo_url)
        scan.public_photo_url = None
