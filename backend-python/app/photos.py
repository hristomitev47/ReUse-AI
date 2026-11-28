"""Снимки: на диск (STORAGE_MODE=local) или в SQL таблицата media_blobs (db — за облак с временен диск).

Частното копие винаги е криптирано с AES-256-GCM. Публично (чисто) копие има САМО докато публикацията в Хъба е
одобрена или избрана. photo_file: "<име>.enc" или "db:<uuid>"; public_photo_url: "/uploads/..." или "/api/media/<uuid>".
"""
import logging
import uuid
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import crypto
from .config import get_settings
from .models import AiIdea, HubPost, MediaBlob, ScannedItem

log = logging.getLogger("reuse_ai.photos")
PRIVATE = "private"
MIME = {"jpg": "image/jpeg", "webp": "image/webp"}
PUBLIC_STATUSES = ("approved", "featured")


def private_path(photo_file: str) -> Path:
    return get_settings().upload_path / PRIVATE / Path(photo_file).name


def _blob_id(reference: str, prefix: str) -> uuid.UUID | None:
    if not reference.startswith(prefix):
        return None
    try:
        return uuid.UUID(reference[len(prefix):])
    except ValueError:
        return None


def store_private(db: Session, data: bytes, ext: str, user_id) -> str:
    """Връща стойността за photo_file. Не commit-ва."""
    if get_settings().storage_mode == "db":
        blob_id = uuid.uuid4()
        db.add(MediaBlob(id=blob_id, user_id=user_id, is_public=False, content_type=MIME[ext],
                         data=crypto.encrypt_file(data, str(blob_id))))
        db.flush()
        return f"db:{blob_id}"
    name = f"{uuid.uuid4().hex}.{ext}.enc"
    path = private_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(crypto.encrypt_file(data, name))
    return name


def read_private(db: Session, photo_file: str) -> tuple[bytes, str]:
    blob_id = _blob_id(photo_file, "db:")
    if blob_id:
        blob = db.get(MediaBlob, blob_id)
        if blob is None or blob.is_public:
            raise FileNotFoundError(photo_file)
        return crypto.decrypt_file(blob.data, str(blob_id)), blob.content_type
    path = private_path(photo_file)
    data = crypto.decrypt_file(path.read_bytes(), path.name)
    return data, MIME.get(path.name.split(".")[-2], "application/octet-stream")


def _public_path(url: str) -> Path | None:
    name = Path(url).name
    return get_settings().upload_path / name if url == f"/uploads/{name}" else None


def delete_files(db: Session, photo_file: str | None, public_url: str | None) -> None:
    """Файлове се трият веднага; редовете в media_blobs — при commit от извикващия."""
    for reference, prefix, path_of in ((photo_file, "db:", private_path), (public_url, "/api/media/", _public_path)):
        if not reference:
            continue
        blob_id = _blob_id(reference, prefix)
        if blob_id:
            db.execute(delete(MediaBlob).where(MediaBlob.id == blob_id))
            continue
        path = path_of(reference)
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
        data, mime = read_private(db, scan.photo_file)
        if get_settings().storage_mode == "db":
            blob_id = uuid.uuid4()
            db.add(MediaBlob(id=blob_id, user_id=scan.user_id, is_public=True, content_type=mime, data=data))
            scan.public_photo_url = f"/api/media/{blob_id}"
        else:
            name = f"{uuid.uuid4().hex}.{'webp' if mime == 'image/webp' else 'jpg'}"
            get_settings().upload_path.mkdir(parents=True, exist_ok=True)
            (get_settings().upload_path / name).write_bytes(data)
            scan.public_photo_url = f"/uploads/{name}"
    elif not shared and scan.public_photo_url:
        delete_files(db, None, scan.public_photo_url)
        scan.public_photo_url = None
