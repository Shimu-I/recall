from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.youtube import (
    CaptionTrack,
    VideoInfo,
    VideoUnavailableError,
)

VID = "dQw4w9WgXcQ"
VTT = (
    "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\n"
    + " ".join(["Embeddings map words to vectors."] * 8)
    + "\n\n00:00:05.000 --> 00:00:09.000\nSecond caption.\n"
)


class FakeYouTube:
    def __init__(self) -> None:
        self.captions = [
            CaptionTrack("en", "manual", "vtt", "https://www.youtube.com/api/timedtext?lang=en"),
            CaptionTrack("en-orig", "auto", "vtt", "https://www.youtube.com/api/timedtext?x=1"),
        ]
        self.fail = False
        self.subtitle = VTT

    def get_info(self, video_id: str) -> VideoInfo:
        if self.fail:
            raise VideoUnavailableError("This video could not be retrieved.")
        return VideoInfo(
            video_id=video_id,
            title="Intro to embeddings",
            channel="Study Channel",
            duration_seconds=600,
            thumbnail_url="https://i.ytimg.com/vi/x/hq.jpg",
            description="desc",
            language="en",
            captions=self.captions,
        )

    def download_subtitle(self, track: CaptionTrack) -> str:
        return self.subtitle


@pytest.fixture
def fake() -> FakeYouTube:
    return FakeYouTube()


@pytest.fixture
def api(settings: Settings, fake: FakeYouTube) -> Iterator[TestClient]:
    with TestClient(create_app(settings, youtube=fake)) as client:
        yield client


def submit(api: TestClient, url: str = f"https://youtu.be/{VID}"):
    return api.post("/api/videos", json={"url": url})


def test_submit_returns_metadata_and_caption_options(api: TestClient) -> None:
    response = submit(api)
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Intro to embeddings"
    assert body["channel"] == "Study Channel"
    assert body["url"] == f"https://www.youtube.com/watch?v={VID}"
    assert body["has_transcript"] is False
    assert {"language": "en", "source": "manual", "name": None} in body["captions"]


def test_resubmitting_same_video_does_not_duplicate(api: TestClient) -> None:
    first = submit(api)
    second = submit(api, f"https://www.youtube.com/watch?v={VID}")
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert len(api.get("/api/videos").json()) == 1


@pytest.mark.parametrize(
    ("url", "code"),
    [
        ("https://evil.example.com/watch?v=dQw4w9WgXcQ", "invalid_youtube_url"),
        ("https://www.youtube.com/playlist?list=PL1234567890", "playlist_not_supported"),
    ],
)
def test_bad_urls_return_422(api: TestClient, url: str, code: str) -> None:
    response = submit(api, url)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


def test_unavailable_video_returns_clear_error(api: TestClient, fake: FakeYouTube) -> None:
    fake.fail = True
    response = submit(api)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "video_unavailable"


def test_fetch_transcript_stores_segments_with_timestamps(api: TestClient) -> None:
    video_id = submit(api).json()["id"]
    response = api.post(f"/api/videos/{video_id}/transcript", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["acquisition_method"] == "youtube_manual"
    assert body["provenance"] == "YouTube manual captions"
    assert body["segment_count"] == 2
    first = body["segments"][0]
    assert first["start_seconds"] == 1.0
    assert first["timestamp_url"] == f"https://www.youtube.com/watch?v={VID}&t=1s"

    again = api.get(f"/api/videos/{video_id}/transcript").json()
    assert again["segment_count"] == 2
    assert api.get(f"/api/videos/{video_id}").json()["has_transcript"] is True


def test_auto_captions_are_labelled_and_warned(api: TestClient, fake: FakeYouTube) -> None:
    fake.captions = [fake.captions[1]]
    video_id = submit(api).json()["id"]
    body = api.post(f"/api/videos/{video_id}/transcript", json={}).json()
    assert body["acquisition_method"] == "youtube_auto"
    assert body["language"] == "en"
    assert any("Auto-generated" in w for w in body["warnings"])


def test_no_captions_explains_and_does_not_store_anything(
    api: TestClient, fake: FakeYouTube
) -> None:
    fake.captions = []
    video_id = submit(api).json()["id"]
    response = api.post(f"/api/videos/{video_id}/transcript", json={})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_captions"
    assert api.get(f"/api/videos/{video_id}/transcript").status_code == 404


def test_corrupted_subtitle_file_is_reported(api: TestClient, fake: FakeYouTube) -> None:
    fake.subtitle = "<html>not subtitles</html>"
    video_id = submit(api).json()["id"]
    response = api.post(f"/api/videos/{video_id}/transcript", json={})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "subtitle_parse_error"


def test_manual_upload_text_and_vtt(api: TestClient) -> None:
    video_id = submit(api).json()["id"]
    text = api.post(
        f"/api/videos/{video_id}/transcript/upload",
        json={"content": "Hello world.\n\nSecond paragraph."},
    ).json()
    assert text["acquisition_method"] == "user"
    assert text["has_timestamps"] is False
    assert any("very short" in w for w in text["warnings"])

    vtt = api.post(
        f"/api/videos/{video_id}/transcript/upload", json={"content": VTT, "language": "en"}
    ).json()
    assert vtt["has_timestamps"] is True
    assert vtt["segment_count"] == 2  # replaced, not appended


def test_upload_validation(api: TestClient) -> None:
    video_id = submit(api).json()["id"]
    assert (
        api.post(f"/api/videos/{video_id}/transcript/upload", json={"content": ""}).status_code
        == 422
    )
    too_big = {"content": "x" * 2_000_001}
    assert api.post(f"/api/videos/{video_id}/transcript/upload", json=too_big).status_code == 422


def test_delete_video_removes_transcript(api: TestClient) -> None:
    video_id = submit(api).json()["id"]
    api.post(f"/api/videos/{video_id}/transcript", json={})
    assert api.delete(f"/api/videos/{video_id}").status_code == 204
    assert api.get(f"/api/videos/{video_id}").status_code == 404
    assert api.get(f"/api/videos/{video_id}/transcript").status_code == 404


def test_unknown_video_is_404(api: TestClient) -> None:
    assert api.get("/api/videos/999").status_code == 404
    assert api.post("/api/videos/999/transcript", json={}).status_code == 404
