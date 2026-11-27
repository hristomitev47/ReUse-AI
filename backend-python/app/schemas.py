import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Category = Literal["furniture", "electronics", "textile", "kitchenware", "toys", "tools", "other"]
Theme = Literal["warm_linen", "dark_moss"]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _clean_list(v: list[str], max_items: int = 20, max_len: int = 40) -> list[str]:
    out = []
    for item in v:
        item = item.strip()
        if item and len(item) <= max_len and item not in out:
            out.append(item)
    return out[:max_items]


# ---------- auth ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    display_name: str = Field(min_length=2, max_length=60)
    city: str = Field(default="София", min_length=2, max_length=80)
    tools: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Паролата е твърде дълга.")
        if not re.search(r"[A-Za-zА-Яа-я]", v) or not re.search(r"\d", v):
            raise ValueError("Паролата трябва да съдържа поне една буква и една цифра.")
        return v

    @field_validator("display_name", "city")
    @classmethod
    def strip_text(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Твърде кратка стойност.")
        return v

    @field_validator("tools")
    @classmethod
    def clean_tools(cls, v: list[str]) -> list[str]:
        return _clean_list(v)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class ProfileOut(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str
    is_verified: bool
    display_name: str
    city: str
    neighborhood: str | None
    bio: str | None
    avatar_url: str | None
    tools: list[str]
    skills: list[str]
    eco_level: int
    eco_points: int
    kg_saved: float
    co2_saved_kg: float
    eur_saved: float
    streak_days: int
    scans_count: int
    hub_posts_count: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    profile: ProfileOut


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=60)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    neighborhood: str | None = Field(default=None, max_length=80)
    bio: str | None = Field(default=None, max_length=280)
    tools: list[str] | None = None
    skills: list[str] | None = None

    @field_validator("tools", "skills")
    @classmethod
    def clean(cls, v):
        return None if v is None else _clean_list(v)


class SettingsOut(Out):
    theme: Theme
    auto_dark_in_evening: bool
    larger_text: bool
    notify_hub_activity: bool
    notify_new_ideas: bool
    profile_public: bool
    show_city_in_posts: bool


class SettingsUpdate(BaseModel):
    theme: Theme | None = None
    auto_dark_in_evening: bool | None = None
    larger_text: bool | None = None
    notify_hub_activity: bool | None = None
    notify_new_ideas: bool | None = None
    profile_public: bool | None = None
    show_city_in_posts: bool | None = None


# ---------- scans / ideas ----------
class IdeaOut(Out):
    id: uuid.UUID
    kind: str
    title: str
    description: str | None
    steps: list
    required_tools: list[str]
    difficulty: str
    est_minutes: int | None


class ScanOut(Out):
    id: uuid.UUID
    title: str
    category: str
    materials: list[str]
    repairability: int | None
    safety_flags: list[str]
    disposal_tip: str | None
    ai_summary: str | None
    photo_url: str | None
    created_at: datetime
    ideas: list[IdeaOut]


# ---------- hub ----------
class PostCreate(BaseModel):
    ai_idea_id: uuid.UUID
    caption: str | None = Field(default=None, max_length=500)


class PostOut(BaseModel):
    id: uuid.UUID
    author_name: str
    author_city: str | None
    caption: str | None
    category: str
    status: str
    likes_count: int
    comments_count: int
    liked_by_me: bool
    photo_url: str | None
    idea: IdeaOut
    item_title: str
    created_at: datetime


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=1000)

    @field_validator("body")
    @classmethod
    def strip_body(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Празен коментар.")
        return v


class CommentOut(BaseModel):
    id: uuid.UUID
    author_name: str
    body: str
    created_at: datetime


# ---------- admin ----------
class AdminUserPatch(BaseModel):
    status: Literal["active", "suspended"] | None = None
    is_verified: bool | None = None
    eco_level: int | None = Field(default=None, ge=1, le=10)
    reason: str | None = Field(default=None, max_length=300)


class AdminPostPatch(BaseModel):
    action: Literal["approve", "feature", "remove", "restore"]
    reason: str | None = Field(default=None, max_length=300)
