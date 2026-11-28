"""SQLAlchemy модели — отговарят на database/schema.sql (DDL се прилага от init_db.py)."""
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, LargeBinary, Index, Integer, Numeric, SmallInteger, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates
from sqlalchemy.types import TypeDecorator

from . import crypto


class Base(DeclarativeBase):
    pass


class Encrypted(TypeDecorator):
    """Прозрачно AES-256-GCM: в Python е обикновен низ, в базата е enc:v1:... обвързан с колоната."""
    impl = Text
    cache_ok = True

    def __init__(self, context: str):
        super().__init__()
        self.context = context

    def process_bind_param(self, value, dialect):
        return None if value is None else crypto.encrypt_text(value, self.context)

    def process_result_value(self, value, dialect):
        return None if value is None else crypto.decrypt_text(value, self.context)


def _pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _fk(target: str, ondelete: str | None = None, primary: bool = False):
    return mapped_column(UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), primary_key=primary)


class User(Base):
    __tablename__ = "users"
    # Индексите огледално повтарят database/schema.sql (проверява се от tests/test_database.py).
    __table_args__ = (
        Index("uq_users_email_blind_index", "email_blind_index", unique=True),
        Index("idx_users_created", text("created_at DESC")),
    )
    id: Mapped[uuid.UUID] = _pk()
    # Търси се само по email_blind_index; самият имейл е нечетим в SQL и в архивите.
    email: Mapped[str] = mapped_column("email_encrypted", Encrypted("users.email_encrypted"))
    email_blind_index: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, default="user")
    status: Mapped[str] = mapped_column(Text, default="active")
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)  # значка от администратор
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)  # потвърден с код
    email_marketing_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")

    @validates("email")
    def _index_email(self, _key, value: str) -> str:
        self.email_blind_index = crypto.blind_index(value)
        return value.strip().lower()

    settings: Mapped["UserSettings"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (Index("idx_profiles_city", "city"),)
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE", primary=True)
    display_name: Mapped[str] = mapped_column(String(60))  # CHECK 2..52 в schema.sql
    city: Mapped[str] = mapped_column(String(80), default="")  # по желание
    neighborhood: Mapped[str | None] = mapped_column(String(80))
    bio: Mapped[str | None] = mapped_column("bio_encrypted", Encrypted("profiles.bio_encrypted"))
    avatar_url: Mapped[str | None] = mapped_column(Text)
    tools: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    skills: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    eco_level: Mapped[int] = mapped_column(SmallInteger, default=1)
    eco_points: Mapped[int] = mapped_column(Integer, default=0)
    kg_saved: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=0)
    co2_saved_kg: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=0)
    eur_saved: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=0)
    streak_days: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user: Mapped[User] = relationship(back_populates="profile")


class UserSettings(Base):
    __tablename__ = "user_settings"
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE", primary=True)
    theme: Mapped[str] = mapped_column(Text, default="warm_linen")
    auto_dark_in_evening: Mapped[bool] = mapped_column(Boolean, default=True)
    larger_text: Mapped[bool] = mapped_column(Boolean, default=False)
    notify_hub_activity: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_new_ideas: Mapped[bool] = mapped_column(Boolean, default=True)
    profile_public: Mapped[bool] = mapped_column(Boolean, default=True)
    show_city_in_posts: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user: Mapped[User] = relationship(back_populates="settings")


class ScannedItem(Base):
    __tablename__ = "scanned_items"
    __table_args__ = (
        Index("idx_scanned_items_user", "user_id", text("created_at DESC")),
        Index("idx_scanned_items_category", "category"),
        Index("idx_scanned_items_created", text("created_at DESC")),
    )
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE")
    photo_url: Mapped[str | None] = mapped_column(Text)
    photo_file: Mapped[str | None] = mapped_column(Text)
    public_photo_url: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(Text, default="other")
    materials: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    repairability: Mapped[int | None] = mapped_column(SmallInteger)
    safety_flags: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    disposal_tip: Mapped[str | None] = mapped_column(Text)
    ai_summary: Mapped[str | None] = mapped_column(Text)
    ai_model: Mapped[str | None] = mapped_column(String(80))
    recognition: Mapped[dict | None] = mapped_column(JSONB)  # марка, цвят, състояние, увереност, други предмети
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user: Mapped[User] = relationship()
    ideas: Mapped[list["AiIdea"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan", order_by="AiIdea.created_at"
    )


class AiIdea(Base):
    __tablename__ = "ai_ideas"
    __table_args__ = (Index("idx_ai_ideas_item", "scanned_item_id"),)
    id: Mapped[uuid.UUID] = _pk()
    scanned_item_id: Mapped[uuid.UUID] = _fk("scanned_items.id", "CASCADE")
    kind: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(140))
    description: Mapped[str | None] = mapped_column(Text)
    steps: Mapped[list] = mapped_column(JSONB, default=list)
    required_tools: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    difficulty: Mapped[str] = mapped_column(Text, default="easy")
    est_minutes: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    scan: Mapped[ScannedItem] = relationship(back_populates="ideas")


class HubPost(Base):
    __tablename__ = "hub_posts"
    __table_args__ = (
        Index("idx_hub_posts_status_category", "status", "category", text("created_at DESC")),
        Index("idx_hub_posts_feed", "status", text("created_at DESC")),
        Index("idx_hub_posts_category", "category"),
        Index("idx_hub_posts_idea", "ai_idea_id"),
    )
    id: Mapped[uuid.UUID] = _pk()
    author_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE")
    ai_idea_id: Mapped[uuid.UUID] = _fk("ai_ideas.id", "CASCADE")
    caption: Mapped[str | None] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(Text, default="other")
    status: Mapped[str] = mapped_column(Text, default="pending")
    likes_count: Mapped[int] = mapped_column(Integer, default=0)
    comments_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    author: Mapped[User] = relationship()
    idea: Mapped[AiIdea] = relationship()


class HubPostLike(Base):
    __tablename__ = "hub_post_likes"
    __table_args__ = (Index("idx_hub_post_likes_user", "user_id"),)  # (post_id, user_id) е покрит от PK
    post_id: Mapped[uuid.UUID] = _fk("hub_posts.id", "CASCADE", primary=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE", primary=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HubComment(Base):
    __tablename__ = "hub_comments"
    __table_args__ = (
        Index("idx_hub_comments_post", "post_id", "created_at"),
        Index("idx_hub_comments_author", "author_id"),
        Index("idx_hub_comments_parent", "parent_id"),
    )
    id: Mapped[uuid.UUID] = _pk()
    post_id: Mapped[uuid.UUID] = _fk("hub_posts.id", "CASCADE")
    author_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE")
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("hub_comments.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(String(1000))
    is_removed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    author: Mapped[User] = relationship()


class AdminModerationLog(Base):
    __tablename__ = "admin_moderation_logs"
    __table_args__ = (
        Index("idx_moderation_logs_admin", "admin_id", text("created_at DESC")),
        Index("idx_moderation_logs_post", "target_post_id"),
        Index("idx_moderation_logs_comment", "target_comment_id"),
        Index("idx_moderation_logs_user", "target_user_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    admin_id: Mapped[uuid.UUID] = _fk("users.id")
    action: Mapped[str] = mapped_column(Text)
    target_post_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("hub_posts.id", ondelete="SET NULL"))
    target_comment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("hub_comments.id", ondelete="SET NULL"))
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SystemSetting(Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[object] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DisposalGuideline(Base):
    __tablename__ = "disposal_guidelines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city: Mapped[str] = mapped_column(Text)
    material: Mapped[str] = mapped_column(Text)
    guidance: Mapped[str] = mapped_column(Text)


class AiUsageLog(Base):
    """Едно извикване към платения AI доставчик — основата за таваните на разхода."""
    __tablename__ = "ai_usage_logs"
    __table_args__ = (
        Index("idx_ai_usage_user_created", "user_id", "created_at"),
        Index("idx_ai_usage_created", "created_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(Text, default="reserved")
    est_cost_eur: Mapped[Decimal] = mapped_column(Numeric(10, 5), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (Index("idx_idempotency_created", "created_at"),)
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE", primary=True)
    endpoint: Mapped[str] = mapped_column(String(40), primary_key=True)
    idem_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # NULL = още се обработва
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EmailVerificationCode(Base):
    __tablename__ = "email_verification_codes"
    __table_args__ = (
        Index("idx_email_codes_user", "user_id", "purpose", text("created_at DESC")),
        Index("idx_email_codes_created", "created_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE")
    purpose: Mapped[str] = mapped_column(Text)
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts_left: Mapped[int] = mapped_column(SmallInteger, default=5)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AdminApplication(Base):
    __tablename__ = "admin_applications"
    __table_args__ = (
        Index("idx_admin_applications_status", "status", text("created_at DESC")),
        Index("idx_admin_applications_email_index", "email_blind_index"),
    )
    id: Mapped[uuid.UUID] = _pk()
    full_name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column("email_encrypted", Encrypted("admin_applications.email_encrypted"))
    email_blind_index: Mapped[str] = mapped_column(String(64))
    city: Mapped[str] = mapped_column(String(80), default="")
    reason: Mapped[str] = mapped_column("reason_encrypted", Encrypted("admin_applications.reason_encrypted"))
    experience: Mapped[str] = mapped_column("experience_encrypted", Encrypted("admin_applications.experience_encrypted"), default="")
    status: Mapped[str] = mapped_column(Text, default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @validates("email")
    def _index_email(self, _key, value: str) -> str:
        self.email_blind_index = crypto.blind_index(value)
        return value.strip().lower()


class MediaBlob(Base):
    """Снимки в базата (STORAGE_MODE=db). Частните са AES-256-GCM шифротекст."""
    __tablename__ = "media_blobs"
    __table_args__ = (Index("idx_media_blobs_user", "user_id"),)
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id", "CASCADE")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    content_type: Mapped[str] = mapped_column(String(40))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
