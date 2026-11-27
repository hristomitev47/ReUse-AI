import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import get_current_user
from ..models import AiIdea, HubComment, HubPost, HubPostLike, ScannedItem, User
from ..schemas import Category, CommentCreate, CommentOut, PostCreate, PostOut
from ..security import RateLimiter
from ..serializers import liked_post_ids, post_out

router = APIRouter(prefix="/api/hub", tags=["hub"])
limit_write = RateLimiter(max_calls=40, per_seconds=60)


def _load_post(db: Session, post_id: uuid.UUID) -> HubPost:
    post = db.query(HubPost).options(
        joinedload(HubPost.author).joinedload(User.profile),
        joinedload(HubPost.idea).joinedload(AiIdea.scan),
    ).filter(HubPost.id == post_id).one_or_none()
    if post is None or post.status == "removed":
        raise HTTPException(status_code=404, detail="Публикацията не е намерена.")
    return post


@router.get("/posts", response_model=list[PostOut])
def list_posts(
    category: Category | None = None, q: str | None = None, limit: int = 30, offset: int = 0,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    stmt = (
        select(HubPost)
        .options(joinedload(HubPost.author).joinedload(User.profile), joinedload(HubPost.idea).joinedload(AiIdea.scan))
        # одобрени/избрани за всички + собствените чакащи на автора
        .where(or_(HubPost.status.in_(["approved", "featured"]), (HubPost.author_id == user.id) & (HubPost.status == "pending")))
        .order_by((HubPost.status == "featured").desc(), HubPost.created_at.desc())
        .limit(max(1, min(limit, 100))).offset(max(offset, 0))
    )
    if category:
        stmt = stmt.where(HubPost.category == category)
    if q and q.strip():
        like = f"%{q.strip()[:60]}%"  # параметризирано — не се слепва в SQL
        stmt = stmt.join(AiIdea, HubPost.ai_idea_id == AiIdea.id).where(or_(AiIdea.title.ilike(like), HubPost.caption.ilike(like)))
    posts = db.scalars(stmt).unique().all()
    liked = liked_post_ids(db, user.id, [p.id for p in posts])
    return [post_out(p, user.id, liked) for p in posts]


@router.post("/posts", response_model=PostOut, status_code=201, dependencies=[Depends(limit_write)])
def create_post(body: PostCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    idea = db.get(AiIdea, body.ai_idea_id)
    scan = db.get(ScannedItem, idea.scanned_item_id) if idea else None
    if idea is None or scan is None or scan.user_id != user.id:
        raise HTTPException(status_code=404, detail="Идеята не е намерена.")  # не разкриваме чужди идеи
    post = HubPost(author_id=user.id, ai_idea_id=idea.id, caption=body.caption, category=scan.category, status="pending")
    try:
        db.add(post)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Тази идея вече е споделена в Хъба.")
    return post_out(_load_post(db, post.id), user.id, set())


@router.post("/posts/{post_id}/like", dependencies=[Depends(limit_write)])
def toggle_like(post_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = _load_post(db, post_id)
    existing = db.get(HubPostLike, (post_id, user.id))
    if existing:
        db.delete(existing)
        liked = False
    else:
        db.add(HubPostLike(post_id=post_id, user_id=user.id))
        liked = True
    db.flush()
    count = db.scalar(select(func.count()).select_from(HubPostLike).where(HubPostLike.post_id == post_id)) or 0
    db.execute(update(HubPost).where(HubPost.id == post.id).values(likes_count=count))
    db.commit()
    return {"liked": liked, "likes_count": count}


@router.get("/posts/{post_id}/comments", response_model=list[CommentOut])
def list_comments(post_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _load_post(db, post_id)
    rows = db.scalars(
        select(HubComment).options(joinedload(HubComment.author).joinedload(User.profile))
        .where(HubComment.post_id == post_id, HubComment.is_removed.is_(False)).order_by(HubComment.created_at)
    ).unique().all()
    return [CommentOut(id=c.id, author_name=c.author.profile.display_name, body=c.body, created_at=c.created_at) for c in rows]


@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=201, dependencies=[Depends(limit_write)])
def add_comment(post_id: uuid.UUID, body: CommentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _load_post(db, post_id)
    c = HubComment(post_id=post_id, author_id=user.id, body=body.body)
    db.add(c)
    db.flush()
    count = db.scalar(select(func.count()).select_from(HubComment).where(HubComment.post_id == post_id, HubComment.is_removed.is_(False))) or 0
    db.execute(update(HubPost).where(HubPost.id == post_id).values(comments_count=count))
    db.commit()
    db.refresh(c)
    return CommentOut(id=c.id, author_name=user.profile.display_name, body=c.body, created_at=c.created_at)
