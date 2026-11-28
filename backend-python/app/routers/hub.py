import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from .. import idempotency
from ..cache import DASHBOARD, cache
from ..db import get_db
from ..deps import get_current_user
from ..models import AiIdea, HubComment, HubPost, HubPostLike, ScannedItem, User
from ..pagination import Page, PageParams, page_dict, page_params
from ..ratelimit import ip_limit, user_limit
from ..sanitize import like_pattern
from ..schemas import Category, CommentCreate, CommentOut, PostCreate, PostOut
from ..serializers import liked_post_ids, post_out, public_author

router = APIRouter(prefix="/api/hub", tags=["hub"])
_DUPLICATE_COMMENT = timedelta(seconds=10)  # двойно изпращане на същия коментар

_feed_limits = [Depends(ip_limit("feed", "rate_feed_per_min", 60)), Depends(user_limit("feed", "rate_feed_per_min", 60))]
_post_limits = [Depends(ip_limit("post", "rate_write_per_min", 60)), Depends(user_limit("post", "rate_post_per_min", 60))]
_write_limits = [Depends(ip_limit("write", "rate_feed_per_min", 60)), Depends(user_limit("write", "rate_write_per_min", 60))]

_WITH_AUTHOR_AND_IDEA = (
    joinedload(HubPost.author).joinedload(User.profile),
    joinedload(HubPost.author).joinedload(User.settings),
    joinedload(HubPost.idea).joinedload(AiIdea.scan),
)


def _visible_to(user: User):
    """Одобрени/избрани за всички + собствените чакащи на автора. Една дефиниция за списък И за достъп по id."""
    return or_(HubPost.status.in_(["approved", "featured"]), (HubPost.author_id == user.id) & (HubPost.status == "pending"))


def _load_post(db: Session, post_id: uuid.UUID, user: User, *, lock: bool = False) -> HubPost:
    not_found = HTTPException(status_code=404, detail="Публикацията не е намерена.")
    if lock:  # сериализира паралелните харесвания/коментари, за да са верни броячите
        if db.scalar(select(HubPost.id).where(HubPost.id == post_id, _visible_to(user)).with_for_update()) is None:
            raise not_found
    post = db.scalars(
        select(HubPost).options(*_WITH_AUTHOR_AND_IDEA).where(HubPost.id == post_id, _visible_to(user))
    ).unique().one_or_none()
    if post is None:
        raise not_found
    return post


@router.get("/posts", response_model=Page[PostOut], dependencies=_feed_limits)
def list_posts(
    category: Category | None = None, q: str | None = None, paging: PageParams = Depends(page_params),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    filters = [_visible_to(user)]
    if category:
        filters.append(HubPost.category == category)
    like = like_pattern(q) if q else None  # параметризирано — не се слепва в SQL
    if like:
        in_idea = select(AiIdea.id).where(AiIdea.id == HubPost.ai_idea_id, AiIdea.title.ilike(like, escape="\\")).exists()
        filters.append(or_(in_idea, HubPost.caption.ilike(like, escape="\\")))
    total = db.scalar(select(func.count()).select_from(HubPost).where(*filters)) or 0
    posts = db.scalars(
        select(HubPost).options(*_WITH_AUTHOR_AND_IDEA).where(*filters)
        .order_by((HubPost.status == "featured").desc(), HubPost.created_at.desc(), HubPost.id)
        .limit(paging.limit).offset(paging.offset)
    ).unique().all()
    liked = liked_post_ids(db, user.id, [p.id for p in posts])
    return page_dict([post_out(p, user.id, liked) for p in posts], total, paging)


@router.post("/posts", response_model=PostOut, status_code=201, dependencies=_post_limits)
def create_post(
    body: PostCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, pattern=idempotency.KEY_PATTERN),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    idea = db.get(AiIdea, body.ai_idea_id)
    scan = db.get(ScannedItem, idea.scanned_item_id) if idea else None
    if idea is None or scan is None or scan.user_id != user.id:
        raise HTTPException(status_code=404, detail="Идеята не е намерена.")  # не разкриваме чужди идеи
    idea_id, category = idea.id, scan.category

    claim = idempotency.claim(db, user.id, "hub.posts", idempotency_key, idempotency.fingerprint(body.model_dump_json().encode()))
    if claim and claim.replay_id:
        response.headers["Idempotent-Replayed"] = "true"
        return post_out(_load_post(db, claim.replay_id, user), user.id, liked_post_ids(db, user.id, [claim.replay_id]))

    post = HubPost(id=uuid.uuid4(), author_id=user.id, ai_idea_id=idea_id, caption=body.caption or None, category=category, status="pending")
    try:
        db.add(post)
        db.flush()  # UNIQUE (author_id, ai_idea_id) — блокира двойна публикация и без Idempotency-Key
        idempotency.complete(db, claim, post.id)
        db.commit()
    except IntegrityError:
        idempotency.release(db, claim)
        raise HTTPException(status_code=409, detail="Тази идея вече е споделена в Хъба.")
    except BaseException:
        idempotency.release(db, claim)
        raise
    cache.invalidate(DASHBOARD)
    return post_out(_load_post(db, post.id, user), user.id, set())


@router.post("/posts/{post_id}/like", dependencies=_write_limits)
def toggle_like(post_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _load_post(db, post_id, user, lock=True)
    removed = db.execute(delete(HubPostLike).where(HubPostLike.post_id == post_id, HubPostLike.user_id == user.id)).rowcount
    if not removed:  # PK (post_id, user_id) — никога две харесвания и никога 500
        db.execute(insert(HubPostLike).values(post_id=post_id, user_id=user.id).on_conflict_do_nothing())
    count = db.scalar(select(func.count()).select_from(HubPostLike).where(HubPostLike.post_id == post_id)) or 0
    db.execute(update(HubPost).where(HubPost.id == post_id).values(likes_count=count))
    db.commit()
    return {"liked": not removed, "likes_count": count}


@router.get("/posts/{post_id}/comments", response_model=Page[CommentOut], dependencies=_feed_limits)
def list_comments(post_id: uuid.UUID, paging: PageParams = Depends(page_params), user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """Страница 1 са най-новите; вътре в страницата редът е хронологичен."""
    _load_post(db, post_id, user)
    visible = (HubComment.post_id == post_id, HubComment.is_removed.is_(False))
    total = db.scalar(select(func.count()).select_from(HubComment).where(*visible)) or 0
    rows = db.scalars(
        select(HubComment)
        .options(joinedload(HubComment.author).joinedload(User.profile), joinedload(HubComment.author).joinedload(User.settings))
        .where(*visible).order_by(HubComment.created_at.desc(), HubComment.id).limit(paging.limit).offset(paging.offset)
    ).unique().all()
    return page_dict([
        CommentOut(id=c.id, author_name=public_author(c.author, user.id)[0], body=c.body, created_at=c.created_at)
        for c in reversed(rows)
    ], total, paging)


@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=201, dependencies=_write_limits)
def add_comment(post_id: uuid.UUID, body: CommentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _load_post(db, post_id, user, lock=True)  # ключалката сериализира паралелните изпращания
    repeated = db.scalar(select(HubComment).where(
        HubComment.post_id == post_id, HubComment.author_id == user.id, HubComment.body == body.body,
        HubComment.is_removed.is_(False), HubComment.created_at > func.clock_timestamp() - _DUPLICATE_COMMENT,
    ).limit(1))
    if repeated:
        db.commit()
        return CommentOut(id=repeated.id, author_name=user.profile.display_name, body=repeated.body, created_at=repeated.created_at)
    c = HubComment(post_id=post_id, author_id=user.id, body=body.body)
    db.add(c)
    db.flush()
    count = db.scalar(select(func.count()).select_from(HubComment).where(HubComment.post_id == post_id, HubComment.is_removed.is_(False))) or 0
    db.execute(update(HubPost).where(HubPost.id == post_id).values(comments_count=count))
    db.commit()
    db.refresh(c)
    return CommentOut(id=c.id, author_name=user.profile.display_name, body=c.body, created_at=c.created_at)
