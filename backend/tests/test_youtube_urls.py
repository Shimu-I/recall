import pytest

from app.services.youtube import InvalidYouTubeUrlError, PlaylistUrlError, parse_youtube_url

VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VID}",
        f"http://youtube.com/watch?v={VID}&t=42s",
        f"https://m.youtube.com/watch?v={VID}",
        f"https://youtu.be/{VID}",
        f"https://youtu.be/{VID}?si=abc",
        f"https://www.youtube.com/shorts/{VID}",
        f"https://www.youtube.com/embed/{VID}",
        f"https://www.youtube.com/live/{VID}",
        f"youtube.com/watch?v={VID}",
        f"https://www.youtube.com/watch?v={VID}&list=PL1234567890&index=3",
        f"  https://youtu.be/{VID}  ",
    ],
)
def test_valid_urls(url: str) -> None:
    parsed = parse_youtube_url(url)
    assert parsed.video_id == VID
    assert parsed.canonical_url == f"https://www.youtube.com/watch?v={VID}"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not a url",
        "https://evil.example.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
        "https://user:pw@www.youtube.com/watch?v=dQw4w9WgXcQ",
        "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "http://127.0.0.1:8000/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch?v=" + "a" * 40,
        "https://www.youtube.com/",
        "https://youtu.be/",
        "https://www.youtube.com/watch?v=dQw4w9WgXc$",
        "x" * 3000,
    ],
)
def test_invalid_urls(url: str) -> None:
    with pytest.raises(InvalidYouTubeUrlError):
        parse_youtube_url(url)


def test_playlist_only_url_is_rejected_with_guidance() -> None:
    with pytest.raises(PlaylistUrlError) as info:
        parse_youtube_url("https://www.youtube.com/playlist?list=PL1234567890")
    assert "single video" in info.value.message
