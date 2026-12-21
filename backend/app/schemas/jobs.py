from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.notes import DetailLevel, GenerationMode, NotesDocument


class GenerateRequest(BaseModel):
    mode: GenerationMode = "organized"
    detail: DetailLevel = "balanced"
    model: str | None = Field(default=None, max_length=128, pattern=r"^[\w.:/-]+$")
    include_description_links: bool = False
    llm_verification: bool = False  # slower: a second model pass over every block


class JobOut(BaseModel):
    id: int
    video_id: int
    status: str
    stage: str | None
    error_message: str | None
    progress_current: int | None
    progress_total: int | None
    note_id: int | None
    attempts: int
    cancel_requested: bool
    params: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class NoteSummary(BaseModel):
    id: int
    video_id: int
    video_title: str | None
    channel: str | None
    thumbnail_url: str | None
    video_url: str
    transcript_language: str | None
    exports: list[str]
    generation_mode: str
    detail_level: str
    model_name: str
    prompt_version: str
    verification_status: str
    created_at: datetime
    updated_at: datetime


class NoteOut(NoteSummary):
    content: NotesDocument


class NoteUpdate(BaseModel):
    content: NotesDocument


class ResourceOut(BaseModel):
    id: int
    video_id: int
    note_id: int | None
    name: str | None
    url: str
    description: str | None
    source_type: Literal["transcript", "description"] | str
    timestamp_seconds: float | None
