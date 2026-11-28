import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, StrictBool, field_validator

from .sanitize import clean_text

Category = Literal["furniture", "electronics", "textile", "kitchenware", "toys", "tools", "other"]
Theme = Literal["warm_linen", "dark_moss"]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class In(BaseModel):
    """Базов входен модел: непознати полета (вкл. __proto__, constructor, role...) се отхвърлят с 422."""
    model_config = ConfigDict(extra="forbid")


# ---------- ограничени низове (почистват се ПРЕДИ проверката за дължина) ----------
def _single(v):
    return clean_text(v) if isinstance(v, str) else v


def _multi(v):
    return clean_text(v, multiline=True) if isinstance(v, str) else v


def _email_length(v: str) -> str:
    if len(v) > 254:
        raise ValueError("Имейлът е твърде дълъг.")
    return v


Email = Annotated[EmailStr, AfterValidator(_email_length)]
DisplayName = Annotated[str, BeforeValidator(_single), Field(min_length=2, max_length=52)]
def _city(v: str) -> str:
    if len(v) == 1:
        raise ValueError("Твърде кратка стойност.")
    return v


# По желание: "" означава "непосочен".
City = Annotated[str, BeforeValidator(_single), Field(max_length=80), AfterValidator(_city)]
Bio = Annotated[str, BeforeValidator(_multi), Field(max_length=280)]
Caption = Annotated[str, BeforeValidator(_multi), Field(max_length=500)]
CommentText = Annotated[str, BeforeValidator(_multi), Field(min_length=1, max_length=500)]
Reason = Annotated[str, BeforeValidator(_single), Field(max_length=300)]
Slug = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")]


def _clean_list(v: list[str], max_items: int = 20, max_len: int = 40) -> list[str]:
    out = []
    for item in v:
        item = clean_text(item)
        if item and len(item) <= max_len and item not in out:
            out.append(item)
    return out[:max_items]


# ---------- auth ----------
class RegisterIn(In):
    email: Email
    password: str = Field(min_length=8, max_length=72)
    display_name: DisplayName
    city: City = ""
    tools: list[str] = Field(default_factory=list, max_length=30)
    email_marketing_opt_in: StrictBool = False  # изрично съгласие; по подразбиране изключено

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        if len(v.encode("utf-8", "surrogatepass")) > 72:
            raise ValueError("Паролата е твърде дълга.")
        if "\x00" in v:
            raise ValueError("Паролата съдържа недопустим символ.")
        if not re.search(r"[A-Za-zА-Яа-я]", v) or not re.search(r"\d", v):  # линейни
            raise ValueError("Паролата трябва да съдържа поне една буква и една цифра.")
        return v

    @field_validator("tools")
    @classmethod
    def clean_tools(cls, v: list[str]) -> list[str]:
        return _clean_list(v)


class LoginIn(In):
    email: Email
    password: str = Field(min_length=1, max_length=72)


def _six_digits(v: str) -> str:
    v = v.strip()
    if len(v) != 6 or not v.isascii() or not v.isdigit():
        raise ValueError("Кодът е от 6 цифри.")
    return v


Code = Annotated[str, AfterValidator(_six_digits)]


class VerifyIn(In):
    email: Email
    code: Code


class ResendIn(In):
    email: Email
    purpose: Literal["register", "login"]


class CodeSentOut(BaseModel):
    requires_verification: bool = True
    email: str
    resend_after_seconds: int


class DeleteAccountIn(In):
    password: str | None = Field(default=None, min_length=1, max_length=72)
    code: Code | None = None


class UnsubscribeIn(In):
    token: str | None = Field(default=None, max_length=200)
    opt_in: StrictBool = False


class EmailOnlyIn(In):
    email: Email


FullName = Annotated[str, BeforeValidator(_single), Field(min_length=2, max_length=80)]
LongReason = Annotated[str, BeforeValidator(_multi), Field(min_length=10, max_length=1000)]
Experience = Annotated[str, BeforeValidator(_multi), Field(max_length=1000)]


class AdminRequestIn(In):
    full_name: FullName
    email: Email
    city: City = ""
    reason: LongReason
    experience: Experience = ""
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("full_name", "city")
    @classmethod
    def no_markup(cls, v: str) -> str:
        if "<" in v or ">" in v:
            raise ValueError("Недопустими символи.")
        return v


class ApplicationPatch(In):
    status: Literal["new", "reviewing", "approved", "rejected"]


class ProfileOut(BaseModel):
    user_id: uuid.UUID
    email: str
    role: str
    is_verified: bool
    display_name: str
    city: str
    avatar_url: str | None
    bio: str | None
    email_verified: bool
    email_marketing_opt_in: bool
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


class ProfileUpdate(In):
    display_name: DisplayName | None = None
    city: City | None = None
    bio: Bio | None = None
    tools: list[str] | None = Field(default=None, max_length=30)

    @field_validator("tools")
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


class SettingsUpdate(In):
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
    recognition: dict | None = None  # ново поле; старите клиенти го пренебрегват


# ---------- hub ----------
class PostCreate(In):
    ai_idea_id: uuid.UUID
    caption: Caption | None = None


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


class CommentCreate(In):
    body: CommentText


class CommentOut(BaseModel):
    id: uuid.UUID
    author_name: str
    body: str
    created_at: datetime


# ---------- admin ----------
class AdminUserPatch(In):
    status: Literal["active", "suspended"] | None = None
    is_verified: bool | None = None
    eco_level: int | None = Field(default=None, ge=1, le=10)
    reason: Reason | None = None


class AdminPostPatch(In):
    action: Literal["approve", "feature", "remove", "restore"]
    reason: Reason | None = None


class CategoryItem(In):
    id: Slug
    name: Annotated[str, BeforeValidator(_single), Field(min_length=1, max_length=40)]


class SafetyRule(In):
    id: Slug
    text: Annotated[str, BeforeValidator(_single), Field(min_length=1, max_length=200)]
    enabled: StrictBool


class GuidelineItem(In):
    city: Annotated[str, BeforeValidator(_single), Field(min_length=1, max_length=80)]  # "*" = всички градове
    material: Annotated[str, BeforeValidator(_single), Field(min_length=1, max_length=80)]
    guidance: Annotated[str, BeforeValidator(_single), Field(min_length=1, max_length=500)]


class SystemSettingsUpdate(In):
    item_categories: list[CategoryItem] | None = Field(default=None, max_length=50)
    safety_rules: list[SafetyRule] | None = Field(default=None, max_length=50)
    cities: list[City] | None = Field(default=None, max_length=200)
    disposal_guidelines: list[GuidelineItem] | None = Field(default=None, max_length=200)

    @field_validator("disposal_guidelines")
    @classmethod
    def unique_guidelines(cls, v):
        if v is not None and len({(g.city, g.material) for g in v}) != len(v):
            raise ValueError("Град и материал не може да се повтарят.")
        return v
