"""yt-dlp wrapper: video metadata and subtitle retrieval (no video or audio download)."""

from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx
import yt_dlp
from yt_dlp.utils import DownloadError

from app.core.errors import RecallError

MAX_SUBTITLE_BYTES = 5 * 1024 * 1024
SUBTITLE_HOSTS = ("youtube.com",)
NETWORK_MARKERS = ("TransportError", "urlopen error", "timed out", "Name or service not known")
NETWORK_MESSAGE = "Could not reach YouTube. Check your internet connection and try again."


class VideoUnavailableError(RecallError):
    status_code = 404
    code = "video_unavailable"


class NoCaptionsError(RecallError):
    status_code = 404
    code = "no_captions"


class SubtitleDownloadError(RecallError):
    status_code = 502
    code = "subtitle_download_failed"


@dataclass(frozen=True)
class CaptionTrack:
    language: str
    source: str  # "manual" | "auto"
    ext: str
    url: str
    name: str | None = None


@dataclass
class VideoInfo:
    video_id: str
    title: str | None
    channel: str | None
    duration_seconds: int | None
    thumbnail_url: str | None
    description: str | None
    language: str | None
    captions: list[CaptionTrack] = field(default_factory=list)


class YouTubeClient(Protocol):
    def get_info(self, video_id: str) -> VideoInfo: ...
    def download_subtitle(self, track: CaptionTrack) -> str: ...


def _tracks(entries: dict[str, list[dict[str, Any]]] | None, source: str) -> list[CaptionTrack]:
    """Keep one WebVTT track per language."""
    tracks: list[CaptionTrack] = []
    for language, formats in (entries or {}).items():
        if language == "live_chat":
            continue
        for fmt in formats or []:
            if fmt.get("ext") == "vtt" and fmt.get("url"):
                tracks.append(CaptionTrack(language, source, "vtt", fmt["url"], fmt.get("name")))
                break
    return tracks


def select_track(
    captions: list[CaptionTrack], preferred: str | None, video_language: str | None
) -> CaptionTrack | None:
    """Pick the best track: manual before auto, preferred language before the video's own.

    Falls back to any other available language rather than failing. Auto-caption tracks
    named "<lang>-orig" are the spoken language and rank above machine translations.
    """
    wanted = [x for x in (preferred, video_language, "en") if x]

    def base(lang: str) -> str:
        return lang.split("-")[0].lower()

    def rank(track: CaptionTrack) -> tuple[int, int, int]:
        lang = track.language.lower()
        lang_rank = len(wanted)
        for i, want in enumerate(wanted):
            if lang == want.lower() or lang == f"{want.lower()}-orig":
                lang_rank = i
                break
            if base(lang) == base(want):
                lang_rank = min(lang_rank, i + 0)  # same language, other region
        source_rank = 0 if track.source == "manual" else 1
        orig_rank = 0 if track.language.endswith("-orig") else 1
        return (lang_rank, source_rank, orig_rank)

    if not captions:
        return None
    if preferred:
        in_language = [c for c in captions if base(c.language) == base(preferred)]
        if in_language:
            return min(in_language, key=rank)
    # Without a preferred language, auto captions are only used in the video's own language
    # (YouTube offers dozens of machine translations that would silently replace the speech).
    manual = [c for c in captions if c.source == "manual"]
    own = [
        c
        for c in captions
        if c.source == "auto"
        and (
            c.language.endswith("-orig")
            or (video_language and base(c.language) == base(video_language))
        )
    ]
    pool = manual + own
    return min(pool, key=rank) if pool else None


class YtDlpClient:
    """Production client. Network access happens only here."""

    def __init__(self, timeout: int = 20) -> None:
        self._timeout = timeout

    def get_info(self, video_id: str) -> VideoInfo:
        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "ignore_no_formats_error": True,
            "socket_timeout": self._timeout,
        }
        try:
            with yt_dlp.YoutubeDL(options) as ydl:  # type: ignore[arg-type]
                info = ydl.extract_info(
                    f"https://www.youtube.com/watch?v={video_id}", download=False
                )
        except DownloadError as exc:
            if any(marker in str(exc) for marker in NETWORK_MARKERS):
                raise VideoUnavailableError(NETWORK_MESSAGE) from exc
            raise VideoUnavailableError(
                "This video could not be retrieved. It may be private, removed, age-restricted "
                "or region-locked. Recall does not bypass access restrictions."
            ) from exc
        except Exception as exc:  # network failures, yt-dlp internal errors
            raise VideoUnavailableError(NETWORK_MESSAGE) from exc
        if not isinstance(info, dict):
            raise VideoUnavailableError("YouTube returned no information for this video.")

        captions = _tracks(info.get("subtitles"), "manual") + _tracks(
            info.get("automatic_captions"), "auto"
        )
        return VideoInfo(
            video_id=video_id,
            title=info.get("title"),
            channel=info.get("channel") or info.get("uploader"),
            duration_seconds=int(info["duration"]) if info.get("duration") else None,
            thumbnail_url=info.get("thumbnail"),
            description=info.get("description"),
            language=info.get("language"),
            captions=captions,
        )

    def download_subtitle(self, track: CaptionTrack) -> str:
        host = (urlsplit(track.url).hostname or "").lower()
        if not any(host == h or host.endswith(f".{h}") for h in SUBTITLE_HOSTS):
            raise SubtitleDownloadError("Refused to fetch captions from an unexpected host.")
        try:
            with (
                httpx.Client(timeout=self._timeout, follow_redirects=False) as http,
                http.stream("GET", track.url) as response,
            ):
                response.raise_for_status()
                chunks: list[bytes] = []
                size = 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_SUBTITLE_BYTES:
                        raise SubtitleDownloadError("The caption file is unexpectedly large.")
                    chunks.append(chunk)
        except SubtitleDownloadError:
            raise
        except httpx.HTTPError as exc:
            raise SubtitleDownloadError(
                "Could not download the captions from YouTube. Try again in a moment."
            ) from exc
        return b"".join(chunks).decode("utf-8", errors="replace")
