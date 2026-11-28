"""SHARED CONTRACT for every team. Owner: P1.

Only P1 edits this file. Ask in chat before changing a field: Team A, B and C,
and the frontend types in `frontend/src/lib/types.ts`, all depend on these names.
"""

from datetime import date as Date
from datetime import datetime
from datetime import time as Time
from typing import Literal

from pydantic import BaseModel, Field

Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
Platform = Literal["instagram", "facebook"]
ALL_WEEKDAYS: list[Weekday] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


# ---------- Context ----------

class ContextItem(BaseModel):
    title: str
    summary: str
    relevance_hint: str
    tags: list[str] = []
    url: str | None = None
    date: Date | None = None


class ContextComponentResult(BaseModel):
    source: str
    status: Literal["ok", "degraded", "error"]
    items: list[ContextItem]
    fetched_at: datetime


class CafeProfile(BaseModel):
    cafe_id: int
    name: str
    city: str
    description: str
    voice_samples: list[str]
    base_hashtags: list[str]


class DailyContext(BaseModel):
    cafe: CafeProfile
    date: Date
    components: dict[str, ContextComponentResult]


# ---------- Suggestions ----------

class Suggestion(BaseModel):
    id: str
    batch_id: str
    date: Date
    idea: str
    caption_de: str
    hashtags: list[str]
    image_url: str
    image_source: Literal["owner_photo", "owner_photo_ai_edited", "ai_generated"]
    source_photo_id: str | None = None
    recommended_time: Time
    rationale: str
    context_refs: list[str] = []
    version: int = 1
    parent_id: str | None = None


class SuggestionBatch(BaseModel):
    batch_id: str
    date: Date
    suggestions: list[Suggestion]


class GenerateSuggestionsRequest(BaseModel):
    date: Date | None = None
    count: int | None = Field(None, ge=1, le=5)
    photo_ids: list[str] = []


class ReviseRequest(BaseModel):
    instruction: str = Field(min_length=1)
    regenerate_image: bool = False
    # The owner picked this photo from the library for the post (a media id from GET /media).
    photo_id: str | None = None


# ---------- Settings ----------

class NudgeConfig(BaseModel):
    enabled: bool = True
    time: Time = Time(9, 0)
    days: list[Weekday] = Field(default_factory=lambda: list(ALL_WEEKDAYS))
    message: str = "Neuer Kuchen heute? Schick mir ein Foto. 📸"
    telegram_chat_id: int | None = None


class Settings(BaseModel):
    suggestion_count: int = Field(3, ge=1, le=5)
    posting_days: list[Weekday] = Field(default_factory=lambda: ["tue", "thu", "sat"])
    posting_time: Time | None = None
    platforms: list[Platform] = Field(default_factory=lambda: ["instagram", "facebook"])
    nudge: NudgeConfig = Field(default_factory=NudgeConfig)
    language: Literal["de"] = "de"


# ---------- Media ----------

class MediaItem(BaseModel):
    id: str
    filename: str
    url: str
    uploaded_at: datetime
    source: Literal["upload", "telegram", "generated"]


# ---------- Posts ----------

class CreatePostsRequest(BaseModel):
    suggestion_ids: list[str] = Field(min_length=1)
    platforms: list[Platform] = Field(min_length=1)
    schedule_at: datetime | None = None


class Post(BaseModel):
    id: str
    suggestion_id: str
    platform: Platform
    status: Literal["scheduled", "publishing", "published", "failed", "dry_run"]
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    meta_post_id: str | None = None
    permalink: str | None = None
    error: str | None = None


# ---------- Comments ----------

class Comment(BaseModel):
    id: str
    platform: Platform
    post_id: str
    author: str
    text: str
    created_at: datetime
    drafted_reply: str | None = None
    replied: bool = False


class ReplyRequest(BaseModel):
    text: str = Field(min_length=1)
