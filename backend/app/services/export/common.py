"""Helpers shared by all exporters. Every format renders the same stored NotesDocument."""

import re
import unicodedata
from urllib.parse import urlsplit

from app.core.errors import RecallError
from app.schemas.notes import Block, NotesDocument, ResourceEntry, Section
from app.services.youtube import timestamp_url

NO_DESCRIPTION = "Description not provided in the transcript."
SAPPHIRE = "1F4E8C"
SAPPHIRE_LIGHT = "E8F0FA"
TEXT_COLOR = "1F2933"


class ExportError(RecallError):
    status_code = 500
    code = "export_failed"


def fmt_time(seconds: float | None) -> str:
    if seconds is None:
        return ""
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def ts_link(doc: NotesDocument, seconds: float | None) -> str | None:
    if seconds is None:
        return None
    return timestamp_url(doc.metadata.youtube_video_id, seconds)


def section_range(section: Section) -> str:
    if section.start_seconds is None:
        return ""
    start = fmt_time(section.start_seconds)
    if section.end_seconds is None or int(section.end_seconds) == int(section.start_seconds):
        return start
    return f"{start}\u2013{fmt_time(section.end_seconds)}"


def block_flag(block: Block) -> str | None:
    if block.verification_status == "needs_review" or block.uncertain:
        return " ".join(block.verification_notes) or "Marked uncertain. Check against the video."
    return None


def resource_label(entry: ResourceEntry) -> str:
    if entry.name:
        return entry.name
    host = urlsplit(entry.url if "//" in entry.url else f"//{entry.url}").hostname
    return host or entry.url


def resource_href(entry: ResourceEntry) -> str:
    return entry.url if entry.url.lower().startswith("http") else f"https://{entry.url}"


def resource_source(doc: NotesDocument, entry: ResourceEntry) -> tuple[str, str | None]:
    label = "Transcript" if entry.source == "transcript" else "Video description"
    if entry.timestamp_seconds is not None:
        label += f" at {fmt_time(entry.timestamp_seconds)}"
    return label, ts_link(doc, entry.timestamp_seconds)


def verification_label(doc: NotesDocument) -> str:
    return {
        "not_verified": "Not verified",
        "verified": "Automatic evidence checks passed (not proof)",
        "needs_review": "Some content needs review",
    }[doc.verification_status]


def mode_label(doc: NotesDocument) -> str:
    return "Strict Extraction" if doc.metadata.mode == "strict" else "Organized Study Notes"


def safe_filename(title: str | None, fallback: str = "notes") -> str:
    """ASCII-only, path-free file stem."""
    text = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()[:60]
    return f"{slug or fallback}-notes"
