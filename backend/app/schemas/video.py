from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VideoSubmit(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class CaptionOption(BaseModel):
    language: str
    source: Literal["manual", "auto"]
    name: str | None = None


class VideoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    youtube_video_id: str
    url: str
    title: str | None
    channel: str | None
    duration_seconds: int | None
    thumbnail_url: str | None
    language: str | None
    created_at: datetime
    has_transcript: bool = False
    # Only present right after submitting a URL (captions are not stored).
    captions: list[CaptionOption] | None = None


class TranscriptFetch(BaseModel):
    language: str | None = Field(default=None, max_length=16, pattern=r"^[A-Za-z0-9_-]+$")


class TranscriptUpload(BaseModel):
    content: str = Field(min_length=1, max_length=2_000_000)
    format: Literal["auto", "srt", "vtt", "text"] = "auto"
    language: str | None = Field(default=None, max_length=16, pattern=r"^[A-Za-z0-9_-]+$")


class SegmentOut(BaseModel):
    index: int
    text: str
    start_seconds: float | None
    end_seconds: float | None
    timestamp_url: str | None


class TranscriptOut(BaseModel):
    id: int
    video_id: int
    acquisition_method: str
    provenance: str
    language: str | None
    created_at: datetime
    segment_count: int
    has_timestamps: bool
    warnings: list[str]
    segments: list[SegmentOut]
