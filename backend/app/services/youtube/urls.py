"""Safe YouTube URL parsing. Only known YouTube hosts are accepted (prevents SSRF)."""

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from app.core.errors import RecallError

MAX_URL_LENGTH = 2048
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
SHORT_HOSTS = {"youtu.be", "www.youtu.be"}
PATH_PREFIXES = ("shorts", "embed", "live", "v")


class InvalidYouTubeUrlError(RecallError):
    status_code = 422
    code = "invalid_youtube_url"


class PlaylistUrlError(RecallError):
    status_code = 422
    code = "playlist_not_supported"


@dataclass(frozen=True)
class ParsedYouTubeUrl:
    video_id: str
    canonical_url: str


def canonical_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def timestamp_url(video_id: str, seconds: float) -> str:
    """Link that opens the video at the given time."""
    return f"{canonical_url(video_id)}&t={max(0, int(seconds))}s"


def parse_youtube_url(raw: str) -> ParsedYouTubeUrl:
    """Validate a user-supplied URL and extract the video ID.

    Supports watch, youtu.be, Shorts, embed and live URLs. A watch URL that also carries a
    playlist parameter is treated as the single video. A playlist-only URL is rejected.
    """
    value = raw.strip()
    if not value or len(value) > MAX_URL_LENGTH:
        raise InvalidYouTubeUrlError("Enter a YouTube video URL.")
    if "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").lower()
    except ValueError as exc:
        raise InvalidYouTubeUrlError("That does not look like a valid URL.") from exc
    if parts.scheme not in {"http", "https"} or parts.username or parts.password:
        raise InvalidYouTubeUrlError("Only plain http(s) YouTube URLs are supported.")
    if host not in YOUTUBE_HOSTS | SHORT_HOSTS:
        raise InvalidYouTubeUrlError("Only YouTube video URLs are supported.")

    candidate: str | None = None
    segments = [s for s in parts.path.split("/") if s]
    query = parse_qs(parts.query)
    if host in SHORT_HOSTS:
        candidate = segments[0] if segments else None
    elif segments and segments[0] == "watch":
        candidate = (query.get("v") or [None])[0]
    elif len(segments) >= 2 and segments[0] in PATH_PREFIXES:
        candidate = segments[1]
    elif segments and segments[0] == "playlist":
        raise PlaylistUrlError(
            "That is a playlist link. Open a single video from it and paste that video's URL."
        )

    if not candidate or not VIDEO_ID_RE.match(candidate):
        raise InvalidYouTubeUrlError("Could not find a valid YouTube video ID in that URL.")
    return ParsedYouTubeUrl(video_id=candidate, canonical_url=canonical_url(candidate))
