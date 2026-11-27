"""Помощни функции, които превръщат ORM обекти в API отговори."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import HubPost, HubPostLike, ScannedItem, User
from .schemas import IdeaOut, PostOut, ProfileOut


def profile_out(db: Session, user: User) -> ProfileOut:
    p = user.profile
    scans = db.scalar(select(func.count()).select_from(ScannedItem).where(ScannedItem.user_id == user.id)) or 0
    posts = db.scalar(select(func.count()).select_from(HubPost).where(HubPost.author_id == user.id)) or 0
    return ProfileOut(
        user_id=user.id, email=user.email, role=user.role, is_verified=user.is_verified,
        display_name=p.display_name, city=p.city, neighborhood=p.neighborhood, bio=p.bio, avatar_url=p.avatar_url,
        tools=list(p.tools or []), skills=list(p.skills or []), eco_level=p.eco_level, eco_points=p.eco_points,
        kg_saved=float(p.kg_saved), co2_saved_kg=float(p.co2_saved_kg), eur_saved=float(p.eur_saved),
        streak_days=p.streak_days, scans_count=scans, hub_posts_count=posts,
    )


def post_out(post: HubPost, viewer_id, liked_ids: set) -> PostOut:
    scan = post.idea.scan
    prof = post.author.profile
    return PostOut(
        id=post.id, author_name=prof.display_name if prof else "Потребител", author_city=prof.city if prof else None,
        caption=post.caption, category=post.category, status=post.status,
        likes_count=post.likes_count, comments_count=post.comments_count,
        liked_by_me=post.id in liked_ids, photo_url=scan.photo_url,
        idea=IdeaOut.model_validate(post.idea), item_title=scan.title, created_at=post.created_at,
    )


def liked_post_ids(db: Session, user_id, post_ids: list) -> set:
    if not post_ids:
        return set()
    rows = db.scalars(select(HubPostLike.post_id).where(HubPostLike.user_id == user_id, HubPostLike.post_id.in_(post_ids)))
    return set(rows)
