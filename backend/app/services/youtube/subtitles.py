"""Subtitle parsing (WebVTT / SRT / plain text) that preserves timestamps.

Parsing strips markup and collapses YouTube's "rolling" auto-caption duplicates, but never
rewrites the speaker's words. The raw subtitle file is stored separately by the caller.
"""

import html
import re
from dataclasses import dataclass

from app.core.errors import RecallError

_TIME = r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})[.,](\d{1,3})"
_CUE_TIMING = re.compile(rf"{_TIME}\s*-->\s*{_TIME}")
_TAG = re.compile(r"<[^>]*>")
_WS = re.compile(r"\s+")


class SubtitleParseError(RecallError):
    status_code = 422
    code = "subtitle_parse_error"


@dataclass(frozen=True)
class Segment:
    text: str
    start: float | None
    end: float | None


def _seconds(h: str | None, m: str, s: str, ms: str) -> float:
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def _clean_line(line: str) -> str:
    return _WS.sub(" ", html.unescape(_TAG.sub("", line))).strip()


def _parse_cues(raw: str) -> list[Segment]:
    text = raw.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    cues: list[Segment] = []
    for block in re.split(r"\n{2,}", text):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            match = _CUE_TIMING.search(line)
            if not match:
                continue
            g = match.groups()
            start = _seconds(*g[0:4])
            end = _seconds(*g[4:8])
            body = [_clean_line(x) for x in lines[i + 1 :]]
            body = [x for x in body if x]
            if body:
                cues.append(Segment(text=" ".join(body), start=start, end=end))
            break
    return cues


def _collapse_rolling(cues: list[Segment]) -> list[Segment]:
    """Remove repeated text from rolling auto-captions.

    YouTube auto-captions repeat the previous line at the start of the next cue. When a cue
    begins with the previous cue's text, keep only the new part. Identical consecutive cues
    are merged by extending the end time.
    """
    result: list[Segment] = []
    for cue in cues:
        text = cue.text
        if result:
            prev = result[-1]
            if text == prev.text:
                result[-1] = Segment(prev.text, prev.start, cue.end)
                continue
            if text.startswith(prev.text + " "):
                text = text[len(prev.text) + 1 :]
            elif prev.text.endswith(text):
                continue
        if text:
            result.append(Segment(text, cue.start, cue.end))
    return result


def parse_subtitles(raw: str) -> list[Segment]:
    """Parse WebVTT or SRT content. Raises SubtitleParseError if no cues are found."""
    segments = _collapse_rolling(_parse_cues(raw))
    if not segments:
        raise SubtitleParseError("The subtitle file contains no readable captions.")
    return segments


def parse_plain_text(raw: str) -> list[Segment]:
    """Plain pasted text: one segment per non-empty paragraph, without timestamps."""
    paragraphs = [_WS.sub(" ", p).strip() for p in re.split(r"\n\s*\n", raw.strip())]
    segments = [Segment(p, None, None) for p in paragraphs if p]
    if not segments:
        raise SubtitleParseError("The transcript is empty.")
    return segments


def looks_like_subtitles(raw: str) -> bool:
    return bool(_CUE_TIMING.search(raw))
