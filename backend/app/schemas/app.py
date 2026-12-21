from datetime import datetime

from pydantic import BaseModel, Field


class DashboardJob(BaseModel):
    id: int
    video_title: str | None
    status: str
    stage: str | None
    updated_at: datetime


class DashboardVideo(BaseModel):
    id: int
    title: str | None
    channel: str | None
    thumbnail_url: str | None
    has_transcript: bool
    created_at: datetime


class DashboardNote(BaseModel):
    id: int
    video_title: str | None
    channel: str | None
    thumbnail_url: str | None
    verification_status: str
    created_at: datetime


class DashboardCurrentJob(BaseModel):
    """The most recent job, shown on the dashboard only while running or after it failed."""

    id: int
    video_id: int
    video_title: str | None
    channel: str | None
    thumbnail_url: str | None
    status: str
    stage: str | None
    progress_current: int | None
    progress_total: int | None
    error_message: str | None


class DashboardStats(BaseModel):
    total_videos: int
    total_notes: int
    total_resources: int
    active_jobs: int
    failed_jobs: int
    current_job: DashboardCurrentJob | None
    recent_videos: list[DashboardVideo]
    recent_notes: list[DashboardNote]
    recent_activity: list[DashboardJob]


class SettingsOut(BaseModel):
    ollama_model: str
    ollama_num_ctx: int
    ollama_max_output_tokens: int
    chunk_target_words: int
    chunk_overlap_segments: int
    ollama_reachable: bool
    installed_models: list[str]
    model_installed: bool


class SettingsUpdate(BaseModel):
    ollama_model: str | None = Field(default=None, max_length=128, pattern=r"^[\w.:/-]+$")
    ollama_num_ctx: int | None = Field(default=None, ge=1024, le=32768)
    ollama_max_output_tokens: int | None = Field(default=None, ge=256, le=8192)
    chunk_target_words: int | None = Field(default=None, ge=100, le=2000)
    chunk_overlap_segments: int | None = Field(default=None, ge=0, le=10)
