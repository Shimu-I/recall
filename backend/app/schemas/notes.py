"""Structured note schemas. The *Draft/Chunk* models are what the LLM must produce;
the stored models add fields the application (not the model) fills in."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

BlockType = Literal[
    "paragraph", "bullets", "steps", "definition", "highlight",
    "table", "code", "example", "warning",
]  # fmt: skip
ItemKind = Literal[
    "topic", "definition", "statement", "procedure", "example", "comparison",
    "term", "tool", "recommendation", "warning", "conclusion",
]  # fmt: skip
GenerationMode = Literal["strict", "organized"]
DetailLevel = Literal["concise", "balanced", "detailed"]


# ---- LLM output: step 2 (extraction) ----
class ExtractedItem(BaseModel):
    kind: ItemKind
    topic: str = Field(min_length=1, max_length=120, description="Short topic label")
    text: str = Field(min_length=1, description="What the speaker said, kept faithful")
    source_segments: list[int] = Field(min_length=1, description="IDs of supporting segments")


class ChunkExtraction(BaseModel):
    items: list[ExtractedItem]


# ---- LLM output: step 4 (section blocks) ----
class BlockDraft(BaseModel):
    type: BlockType
    text: str | None = None  # paragraph, definition body, highlight, warning, example, code
    items: list[str] = Field(default_factory=list)  # bullets, steps
    term: str | None = None  # definition
    headers: list[str] = Field(default_factory=list)  # table
    rows: list[list[str]] = Field(default_factory=list)  # table
    emphasis: Literal["explicit", "extracted"] | None = None  # highlight only
    uncertain: bool = False
    source_segments: list[int] = Field(min_length=1)


class SectionDraft(BaseModel):
    blocks: list[BlockDraft]


# ---- Stored document ----
class Block(BlockDraft):
    verification_status: Literal["unverified", "supported", "needs_review"] = "unverified"
    verification_notes: list[str] = Field(default_factory=list)


class Section(BaseModel):
    heading: str
    start_seconds: float | None = None
    end_seconds: float | None = None
    blocks: list[Block]


class Takeaway(BaseModel):
    text: str
    source_segments: list[int]


class ResourceEntry(BaseModel):
    name: str | None = None
    url: str
    description: str | None = None  # None means: not provided in the source
    source: Literal["transcript", "description"]
    timestamp_seconds: float | None = None
    source_segment: int | None = None
    context: str | None = None  # the speaker's own words around the link
    mentions: int = 1
    verified: bool | None = None


class NotesMetadata(BaseModel):
    video_title: str | None
    channel: str | None
    video_url: str
    youtube_video_id: str
    duration_seconds: int | None
    transcript_language: str | None
    transcript_source: str
    mode: GenerationMode
    detail: DetailLevel
    model: str
    prompt_version: str
    generated_at: datetime


class VerificationSummary(BaseModel):
    blocks: int
    supported: int
    needs_review: int
    resources_checked: int
    resources_unverified: int
    second_pass_used: bool


class NotesDocument(BaseModel):
    metadata: NotesMetadata
    sections: list[Section]
    key_takeaways: list[Takeaway] = Field(default_factory=list)
    resources: list[ResourceEntry] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    verification_status: Literal["not_verified", "verified", "needs_review"] = "not_verified"
    verification: VerificationSummary | None = None
