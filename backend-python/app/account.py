"""Пълно изтриване на профил: редове в SQL (каскадно) + качените файлове + поправка на броячите."""
import logging
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .models import AdminApplication, HubComment, HubPost, HubPostLike, ScannedItem, User

log = logging.getLogger("reuse_ai.account")


def _remove_files(urls: list[str]) -> None:
    root = get_settings().upload_path
    for url in urls:
        name = Path(url).name
        if url != f"/uploads/{name}":  # само файлове директно в нашата папка
            continue
        try:
            (root / name).unlink(missing_ok=True)
        except OSError:
            log.error("Файл от изтрит профил не можа да бъде премахнат: %s", name)


def delete_account(db: Session, user: User) -> None:
    """Изисква вече проверена самоличност. Вдига IntegrityError, ако има записи, които не позволяват изтриване."""
    user_id, email, verified = user.id, user.email.lower(), user.email_verified
    photos = [u for u in db.scalars(select(ScannedItem.photo_url).where(ScannedItem.user_id == user_id)) if u]
    # Чужди публикации, чиито броячи ще се променят.
    touched = set(db.scalars(select(HubPostLike.post_id).where(HubPostLike.user_id == user_id)))
    touched |= set(db.scalars(select(HubComment.post_id).where(HubComment.author_id == user_id)))

    # Всичко останало пада по ON DELETE CASCADE: profiles, user_settings, scanned_items, ai_ideas, hub_posts,
    # hub_comments, hub_post_likes, email_verification_codes, idempotency_keys.
    # ai_usage_logs остават анонимни (user_id -> NULL), за да не се нулират таваните за разход.
    db.execute(delete(User).where(User.id == user_id))
    if verified:  # имейлът е доказано негов -> и кандидатурите от сайта с него
        db.execute(delete(AdminApplication).where(func.lower(AdminApplication.email) == email))
    if touched:
        db.execute(update(HubPost).where(HubPost.id.in_(touched)).values(
            likes_count=select(func.count()).select_from(HubPostLike).where(HubPostLike.post_id == HubPost.id).scalar_subquery(),
            comments_count=select(func.count()).select_from(HubComment)
            .where(HubComment.post_id == HubPost.id, HubComment.is_removed.is_(False)).scalar_subquery(),
        ).execution_options(synchronize_session=False))
    db.commit()
    _remove_files(photos)  # след commit: при отказана транзакция файловете остават
