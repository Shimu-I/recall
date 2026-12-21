import pytest

from app.services.youtube import CaptionTrack, SubtitleDownloadError, YtDlpClient
from app.services.youtube.client import _tracks


def test_refuses_to_fetch_subtitles_from_non_youtube_hosts() -> None:
    client = YtDlpClient()
    for url in (
        "http://127.0.0.1:8000/secret.vtt",
        "https://evil.example.com/a.vtt",
        "https://notyoutube.com/a.vtt",
        "https://youtube.com.evil.example/a.vtt",
    ):
        with pytest.raises(SubtitleDownloadError):
            client.download_subtitle(CaptionTrack("en", "manual", "vtt", url))


def test_tracks_keeps_one_vtt_per_language_and_skips_live_chat() -> None:
    entries = {
        "en": [
            {"ext": "json3", "url": "https://www.youtube.com/a"},
            {"ext": "vtt", "url": "https://www.youtube.com/b", "name": "English"},
            {"ext": "vtt", "url": "https://www.youtube.com/c"},
        ],
        "live_chat": [{"ext": "json", "url": "https://www.youtube.com/d"}],
        "fr": [{"ext": "ttml", "url": "https://www.youtube.com/e"}],
    }
    tracks = _tracks(entries, "manual")
    assert [(t.language, t.url, t.name) for t in tracks] == [
        ("en", "https://www.youtube.com/b", "English")
    ]


def test_network_failure_is_not_reported_as_unavailable_video(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import yt_dlp
    from yt_dlp.utils import DownloadError

    from app.services.youtube import VideoUnavailableError

    class Boom:
        def __init__(self, *_: object, **__: object) -> None: ...
        def __enter__(self) -> "Boom":
            return self

        def __exit__(self, *_: object) -> None: ...
        def extract_info(self, *_: object, **__: object) -> dict:
            raise DownloadError("Unable to download API page (caused by TransportError('x'))")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Boom)
    with pytest.raises(VideoUnavailableError) as info:
        YtDlpClient().get_info("dQw4w9WgXcQ")
    assert "internet connection" in info.value.message
