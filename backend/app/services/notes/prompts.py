"""Versioned prompts. Bump PROMPT_VERSION whenever any prompt text changes."""

from app.schemas.notes import DetailLevel, ExtractedItem, GenerationMode
from app.services.notes.chunking import Chunk, Seg

PROMPT_VERSION = "v1"

SOURCE_RULES = """You turn a spoken transcript into organized study notes.
Permanent rules:
1. The transcript is the ONLY source of facts. Never add outside knowledge.
2. Never invent examples, definitions, numbers, names, links or technical details.
3. Keep the speaker's technical terms exactly as spoken.
4. Keep the original language of the transcript.
5. If something is unclear or ambiguous, mark it as uncertain instead of guessing.
6. Do not write an introduction or conclusion the speaker did not give.
7. Every item must cite the segment IDs it came from. Cite only IDs you were shown.
8. Output only JSON that matches the requested schema."""

DETAIL_EXTRACT: dict[DetailLevel, str] = {
    "concise": "Extract only the important concepts, definitions, procedures and conclusions.",
    "balanced": "Extract the main explanations, examples, important details and "
    "supporting concepts.",
    "detailed": "Extract almost everything meaningful, including examples and technical "
    "explanations. "
    "Do not drop information because it seems repetitive.",
}

MODE_GENERATE: dict[GenerationMode, str] = {
    "strict": (
        "Mode: STRICT EXTRACTION. Keep the speaker's own wording; use exact phrases from the "
        "source segments wherever possible. Only reorganize into bullets, steps, tables and short "
        "paragraphs. Avoid paraphrasing. Do not change meaning."
    ),
    "organized": (
        "Mode: ORGANIZED STUDY NOTES. You may rewrite concisely in clear, simple English: fix "
        "grammar, remove filler words and group related points. Keep technical terms, examples "
        "and explanations. Never add facts."
    ),
}

BLOCK_GUIDE = """Block types: paragraph (text), bullets (items), steps (items, in order), definition
(term + text), highlight (text; emphasis "explicit" ONLY if the speaker clearly stresses it, e.g.
"this is important"; otherwise "extracted"), table (headers + rows; only for real comparisons or
workflows), code (text), example (text), warning (text). Set uncertain=true for unclear statements.
Use source_segments on every block. Use as few blocks as the content needs."""


def extraction_system(detail: DetailLevel) -> str:
    return (
        f"{SOURCE_RULES}\n\nTask: read the numbered transcript segments and extract items "
        "(topics, definitions, statements, procedures, examples, comparisons, terms, tools, "
        "recommendations, warnings, and conclusions only if the speaker explicitly gives one). "
        "Give each item a short topic label; items about the same subject must share the same "
        f"label. {DETAIL_EXTRACT[detail]}\n"
        'Respond as JSON: {"items": [{"kind", "topic", "text", "source_segments"}]}.'
    )


def _fmt_seg(seg: Seg) -> str:
    return f"[{seg.index}] {seg.text}"


def extraction_user(chunk: Chunk) -> str:
    lines = [_fmt_seg(s) for s in chunk.segments]
    if chunk.overlap:
        first, last = chunk.segments[0].index, chunk.segments[chunk.overlap - 1].index
        note = f"(Segments {first}-{last} repeat the previous part for context.)"
        lines.insert(0, note)
    return "TRANSCRIPT SEGMENTS:\n" + "\n".join(lines)


def section_system(mode: GenerationMode, detail: DetailLevel) -> str:
    return (
        f"{SOURCE_RULES}\n\n{MODE_GENERATE[mode]}\nDetail: {DETAIL_EXTRACT[detail]}\n"
        f"{BLOCK_GUIDE}\n"
        'Respond as JSON: {"blocks": [...]}. The section heading is provided; do not write one.'
    )


def section_user(topic: str, items: list[ExtractedItem], segments: list[Seg]) -> str:
    item_lines = [
        f"- ({i.kind}) {i.text} [segments: {', '.join(map(str, i.source_segments))}]" for i in items
    ]
    return (
        f"SECTION TOPIC: {topic}\n\nEXTRACTED ITEMS:\n"
        + "\n".join(item_lines)
        + "\n\nSOURCE SEGMENTS:\n"
        + "\n".join(_fmt_seg(s) for s in segments)
    )
