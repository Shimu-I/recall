"""Multi-stage note generation: chunk -> extract -> organize -> write sections -> assemble."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.schemas.notes import (
    Block,
    BlockDraft,
    ChunkExtraction,
    DetailLevel,
    ExtractedItem,
    GenerationMode,
    NotesDocument,
    NotesMetadata,
    Section,
    SectionDraft,
    Takeaway,
)
from app.services.llm import LlmClient, LlmOutputError
from app.services.notes import prompts
from app.services.notes.chunking import Seg, make_chunks
from app.services.notes.resources import resources_from_description, resources_from_transcript

T = TypeVar("T", bound=BaseModel)
MAX_ATTEMPTS = 3
BATCH_MAX_ITEMS = 12
BATCH_MAX_SOURCE_WORDS = 450

STAGE_EXTRACT = "extracting_information"
STAGE_GENERATE = "generating_notes"


class JobCancelledError(Exception):
    pass


@dataclass(frozen=True)
class GenerationParams:
    mode: GenerationMode
    detail: DetailLevel
    model: str
    include_description_links: bool = False
    llm_verification: bool = False


@dataclass(frozen=True)
class SourceInfo:
    video_title: str | None
    channel: str | None
    video_url: str
    youtube_video_id: str
    duration_seconds: int | None
    description: str | None
    transcript_language: str | None
    transcript_source: str


@dataclass
class Hooks:
    on_stage: Callable[[str, int | None, int | None], None]
    save_checkpoint: Callable[[dict[str, Any]], None]
    is_cancelled: Callable[[], bool]


def _norm(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text.lower()).strip()


def _norm_topic(topic: str) -> str:
    return re.sub(r"\s+", " ", _norm(topic))


class NotesPipeline:
    def __init__(self, llm: LlmClient, settings: Settings) -> None:
        self._llm = llm
        self._settings = settings

    # ---- LLM call with schema validation and bounded retries ----
    def _call(
        self, model_cls: type[T], *, params: GenerationParams, system: str, user: str, hooks: Hooks
    ) -> T:
        schema = model_cls.model_json_schema()
        prompt = user
        last_error = ""
        for _ in range(MAX_ATTEMPTS):
            if hooks.is_cancelled():
                raise JobCancelledError
            raw = self._llm.chat_json(model=params.model, system=system, user=prompt, schema=schema)
            try:
                return model_cls.model_validate_json(raw)
            except ValidationError as exc:
                last_error = (
                    str(exc.errors()[0].get("msg", "invalid")) if exc.errors() else "invalid"
                )
                prompt = (
                    f"{user}\n\nYour previous reply was not valid ({last_error}). "
                    "Reply again with ONLY JSON that matches the schema."
                )
        raise LlmOutputError(
            "The model did not return valid structured output after several attempts. "
            "Try a different or larger model."
        )

    def run(
        self,
        *,
        source: SourceInfo,
        segments: list[Seg],
        params: GenerationParams,
        checkpoint: dict[str, Any],
        hooks: Hooks,
    ) -> NotesDocument:
        warnings: list[str] = []
        valid_ids = {s.index for s in segments}
        by_id = {s.index: s for s in segments}
        extractions: dict[str, list[dict[str, Any]]] = checkpoint.setdefault("extractions", {})
        written: dict[str, list[dict[str, Any]]] = checkpoint.setdefault("sections", {})

        # Step 1-2: chunk and extract
        chunks = make_chunks(
            segments, self._settings.chunk_target_words, self._settings.chunk_overlap_segments
        )
        for chunk in chunks:
            hooks.on_stage(STAGE_EXTRACT, chunk.index + 1, len(chunks))
            key = str(chunk.index)
            if key in extractions:
                continue
            result = self._call(
                ChunkExtraction,
                params=params,
                system=prompts.extraction_system(params.detail),
                user=prompts.extraction_user(chunk),
                hooks=hooks,
            )
            allowed = {s.index for s in chunk.segments}
            kept: list[dict[str, Any]] = []
            for item in result.items:
                ids = [i for i in item.source_segments if i in allowed]
                if not ids:
                    warnings.append(
                        f"Dropped an extracted item with no valid source segment ({item.topic})."
                    )
                    continue
                kept.append(item.model_copy(update={"source_segments": ids}).model_dump())
            extractions[key] = kept
            hooks.save_checkpoint(checkpoint)

        # Step 3: organize items into topic groups (deterministic, order of first appearance)
        items: list[ExtractedItem] = []
        seen: set[tuple[str, str]] = set()
        for chunk in chunks:
            for raw_item in extractions[str(chunk.index)]:
                item = ExtractedItem.model_validate(raw_item)
                dedupe_key = (_norm_topic(item.topic), _norm(item.text))
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                items.append(item)
        groups: dict[str, list[ExtractedItem]] = {}
        headings: dict[str, str] = {}
        for item in items:
            gkey = _norm_topic(item.topic) or "general"
            groups.setdefault(gkey, []).append(item)
            headings.setdefault(gkey, item.topic.strip())

        batches: list[tuple[str, int, list[ExtractedItem]]] = []
        for gkey, group_items in groups.items():
            batch: list[ExtractedItem] = []
            words = 0
            n = 0
            for item in group_items:
                item_words = sum(
                    len(by_id[i].text.split()) for i in item.source_segments if i in by_id
                )
                if batch and (
                    len(batch) >= BATCH_MAX_ITEMS or words + item_words > BATCH_MAX_SOURCE_WORDS
                ):
                    batches.append((gkey, n, batch))
                    batch, words, n = [], 0, n + 1
                batch.append(item)
                words += item_words
            if batch:
                batches.append((gkey, n, batch))

        # Step 4: write each section's blocks
        blocks_by_group: dict[str, list[Block]] = {}
        for number, (gkey, n, batch_items) in enumerate(batches):
            hooks.on_stage(STAGE_GENERATE, number + 1, len(batches))
            ckey = f"{gkey}:{n}"
            if ckey not in written:
                ids = sorted(
                    {i for it in batch_items for i in it.source_segments if i in valid_ids}
                )
                draft = self._call(
                    SectionDraft,
                    params=params,
                    system=prompts.section_system(params.mode, params.detail),
                    user=prompts.section_user(headings[gkey], batch_items, [by_id[i] for i in ids]),
                    hooks=hooks,
                )
                allowed = set(ids)
                kept_blocks: list[dict[str, Any]] = []
                for block in draft.blocks:
                    cleaned = [i for i in block.source_segments if i in allowed]
                    if not cleaned or not _has_content(block):
                        warnings.append(
                            f"Dropped an unusable or unsourced block in '{headings[gkey]}'."
                        )
                        continue
                    kept_blocks.append(
                        block.model_copy(update={"source_segments": cleaned}).model_dump()
                    )
                written[ckey] = kept_blocks
                hooks.save_checkpoint(checkpoint)
            blocks_by_group.setdefault(gkey, []).extend(
                Block.model_validate(b) for b in written[ckey]
            )

        sections = [
            self._section(headings[g], blks, by_id) for g, blks in blocks_by_group.items() if blks
        ]
        takeaways = [
            Takeaway(text=i.text, source_segments=i.source_segments)
            for i in items
            if i.kind == "conclusion"
        ]
        resources = resources_from_transcript(segments)
        if params.include_description_links:
            known = {r.url.lower() for r in resources}
            resources += [
                r
                for r in resources_from_description(source.description)
                if r.url.lower() not in known
            ]
        if not sections:
            warnings.append("No notes could be produced from this transcript.")

        return NotesDocument(
            metadata=NotesMetadata(
                video_title=source.video_title,
                channel=source.channel,
                video_url=source.video_url,
                youtube_video_id=source.youtube_video_id,
                duration_seconds=source.duration_seconds,
                transcript_language=source.transcript_language,
                transcript_source=source.transcript_source,
                mode=params.mode,
                detail=params.detail,
                model=params.model,
                prompt_version=prompts.PROMPT_VERSION,
                generated_at=datetime.now(UTC),
            ),
            sections=sections,
            key_takeaways=takeaways,
            resources=resources,
            warnings=sorted(set(warnings)),
        )

    @staticmethod
    def _section(heading: str, blocks: list[Block], by_id: dict[int, Seg]) -> Section:
        ids = sorted({i for b in blocks for i in b.source_segments if i in by_id})
        starts = [by_id[i].start for i in ids if by_id[i].start is not None]
        ends = [by_id[i].end for i in ids if by_id[i].end is not None]
        return Section(
            heading=heading,
            start_seconds=min(starts) if starts else None,
            end_seconds=max(ends) if ends else None,
            blocks=blocks,
        )


def _has_content(block: BlockDraft) -> bool:
    if block.type in {"bullets", "steps"}:
        return any(i.strip() for i in block.items)
    if block.type == "table":
        return bool(block.headers) and bool(block.rows)
    return bool((block.text or "").strip())
