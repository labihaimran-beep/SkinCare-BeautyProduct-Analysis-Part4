from datetime import datetime, timezone
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer, field_validator

from .utils import normalize_tags

Privacy = Literal["public", "unlisted", "private"]
PostStatus = Literal["scheduled", "pending", "success", "failed"]


def _iso_z(d: datetime) -> str:
    return d.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


UTCDateTime = Annotated[datetime, PlainSerializer(_iso_z, return_type=str)]


def _no_brackets(v: Optional[str]) -> Optional[str]:
    if v is not None and ("<" in v or ">" in v):
        raise ValueError("'<' and '>' are not allowed (YouTube rejects them)")
    return v


def _tags_ok(v):
    if v is None:
        return v
    tags = normalize_tags(v)
    if sum(len(t) + 1 for t in tags) > 480:
        raise ValueError("Tags are too long (YouTube allows about 500 characters in total)")
    return tags


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORM):
    id: int
    email: str
    name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- projects ----------
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    brand: str = Field("", max_length=120)
    category: str = Field("", max_length=120)
    product_url: str = Field("", max_length=500)
    title: str = Field("", max_length=100)
    description: str = Field("", max_length=5000)
    tags: list[str] = []

    _v_title = field_validator("title", "description")(_no_brackets)
    _v_tags = field_validator("tags")(_tags_ok)


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    brand: Optional[str] = Field(None, max_length=120)
    category: Optional[str] = Field(None, max_length=120)
    product_url: Optional[str] = Field(None, max_length=500)
    title: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=5000)
    tags: Optional[list[str]] = None

    _v_title = field_validator("title", "description")(_no_brackets)
    _v_tags = field_validator("tags")(_tags_ok)


class ImageUpdate(BaseModel):
    angle: str = Field(min_length=1, max_length=60)


class ImageOut(BaseModel):
    id: int
    filename: str
    angle: str
    size: int
    url: Optional[str]


class ProjectOut(BaseModel):
    id: int
    name: str
    brand: str
    category: str
    product_url: str
    title: str
    description: str
    tags: list[str]
    images: list[ImageOut]
    video_count: int
    created_at: UTCDateTime
    updated_at: UTCDateTime


# ---------- videos ----------
class VideoUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=5000)
    tags: Optional[list[str]] = None
    privacy: Optional[Privacy] = None
    category_id: Optional[str] = Field(None, max_length=10)
    made_for_kids: Optional[bool] = None
    project_id: Optional[int] = None
    clear_project: bool = False

    _v_title = field_validator("title", "description")(_no_brackets)
    _v_tags = field_validator("tags")(_tags_ok)


class VideoOut(BaseModel):
    id: int
    project_id: Optional[int]
    project_name: Optional[str]
    title: str
    description: str
    tags: list[str]
    privacy: str
    category_id: str
    made_for_kids: bool
    filename: str
    content_type: str
    size: int
    playback_url: Optional[str]
    thumbnail_url: Optional[str]
    active_post_status: Optional[str]
    created_at: UTCDateTime


# ---------- scheduled posts ----------
def _aware_to_utc(v: Optional[datetime]) -> Optional[datetime]:
    if v is None:
        return v
    if v.tzinfo is None:
        raise ValueError("scheduled_at must include a timezone offset (e.g. 2026-12-01T09:00:00Z)")
    return v.astimezone(timezone.utc).replace(tzinfo=None)


class PostCreate(BaseModel):
    video_id: int
    scheduled_at: datetime
    title: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=5000)
    tags: Optional[list[str]] = None
    privacy: Optional[Privacy] = None

    _v_when = field_validator("scheduled_at")(_aware_to_utc)
    _v_title = field_validator("title", "description")(_no_brackets)
    _v_tags = field_validator("tags")(_tags_ok)


class PostUpdate(BaseModel):
    scheduled_at: Optional[datetime] = None
    title: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=5000)
    tags: Optional[list[str]] = None
    privacy: Optional[Privacy] = None

    _v_when = field_validator("scheduled_at")(_aware_to_utc)
    _v_title = field_validator("title", "description")(_no_brackets)
    _v_tags = field_validator("tags")(_tags_ok)


class PostOut(BaseModel):
    id: int
    video_id: Optional[int]
    video_title: str
    title: str
    description: str
    tags: list[str]
    privacy: str
    status: PostStatus
    scheduled_at: UTCDateTime
    next_run_at: UTCDateTime
    attempts: int
    max_attempts: int
    last_error: Optional[str]
    warning: Optional[str]
    youtube_video_id: Optional[str]
    youtube_url: Optional[str]
    published_at: Optional[UTCDateTime]
    thumbnail_url: Optional[str]
    created_at: UTCDateTime


# ---------- youtube / dashboard ----------
class ChannelOut(BaseModel):
    channel_id: str
    title: str
    thumbnail: str
    status: str
    connected_at: UTCDateTime


class YouTubeStatusOut(BaseModel):
    mode: str
    connected: bool
    channel: Optional[ChannelOut]


class DashboardOut(BaseModel):
    counts: dict[str, int]
    totals: dict[str, int]
    youtube: YouTubeStatusOut
    upcoming: list[PostOut]
    recent_published: list[PostOut]
    recent_failed: list[PostOut]
