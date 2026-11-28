"""Пълно изтриване на профил: редове в SQL (каскадно) + качените файлове + поправка на броячите."""
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from . import photos
from .models import AdminApplication, HubComment, HubPost, HubPostLike, ScannedItem, User

def delete_account(db: Session, user: User) -> None:
    """Изисква вече проверена самоличност. Вдига IntegrityError, ако има записи, които не позволяват изтриване."""
    user_id, email_index, verified = user.id, user.email_blind_index, user.email_verified
    files = db.execute(select(ScannedItem.photo_file, ScannedItem.public_photo_url).where(ScannedItem.user_id == user_id)).all()
    # Чужди публикации, чиито броячи ще се променят.
    touched = set(db.scalars(select(HubPostLike.post_id).where(HubPostLike.user_id == user_id)))
    touched |= set(db.scalars(select(HubComment.post_id).where(HubComment.author_id == user_id)))

    # Всичко останало пада по ON DELETE CASCADE: profiles, user_settings, scanned_items, ai_ideas, hub_posts,
    # hub_comments, hub_post_likes, email_verification_codes, idempotency_keys.
    # ai_usage_logs остават анонимни (user_id -> NULL), за да не се нулират таваните за разход.
    db.execute(delete(User).where(User.id == user_id))
    if verified:  # имейлът е доказано негов -> и кандидатурите от сайта с него
        db.execute(delete(AdminApplication).where(AdminApplication.email_blind_index == email_index))
    if touched:
        db.execute(update(HubPost).where(HubPost.id.in_(touched)).values(
            likes_count=select(func.count()).select_from(HubPostLike).where(HubPostLike.post_id == HubPost.id).scalar_subquery(),
            comments_count=select(func.count()).select_from(HubComment)
            .where(HubComment.post_id == HubPost.id, HubComment.is_removed.is_(False)).scalar_subquery(),
        ).execution_options(synchronize_session=False))
    db.commit()
    for photo_file, public_url in files:  # след commit: при отказана транзакция файловете остават
        photos.delete_files(db, photo_file, public_url)  # редовете в media_blobs вече паднаха каскадно
