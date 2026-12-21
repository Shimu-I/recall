"""Deterministic link extraction. URLs are copied verbatim from the source, never generated."""

import re

from app.schemas.notes import ResourceEntry
from app.services.notes.chunking import Seg

URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"')\]]+", re.IGNORECASE)
BARE_RE = re.compile(
    r"(?<![@\w/.-])(?:[a-z0-9-]+\.)+(?:com|org|io|dev|ai|net|edu|app|co)(?:/[^\s<>\"')\]]*)?(?![\w-])",
    re.IGNORECASE,
)
TRAILING = ".,;:!?"


def _clean(url: str) -> str:
    return url.rstrip(TRAILING)


def extract_urls(text: str) -> list[str]:
    found: list[str] = []
    spans: list[tuple[int, int]] = []
    for match in URL_RE.finditer(text):
        found.append(_clean(match.group(0)))
        spans.append(match.span())
    for match in BARE_RE.finditer(text):
        if any(s <= match.start() < e for s, e in spans):
            continue
        found.append(_clean(match.group(0)))
    return found


def resources_from_transcript(segments: list[Seg]) -> list[ResourceEntry]:
    by_url: dict[str, ResourceEntry] = {}
    for seg in segments:
        for url in extract_urls(seg.text):
            key = url.lower()
            if key in by_url:
                by_url[key].mentions += 1
                continue
            by_url[key] = ResourceEntry(
                url=url,
                source="transcript",
                timestamp_seconds=seg.start,
                source_segment=seg.index,
                context=seg.text,
            )
    return list(by_url.values())


def resources_from_description(description: str | None) -> list[ResourceEntry]:
    """Links from the video description. Kept separate: these are not spoken statements."""
    seen: dict[str, ResourceEntry] = {}
    for url in extract_urls(description or ""):
        seen.setdefault(url.lower(), ResourceEntry(url=url, source="description"))
    return list(seen.values())
