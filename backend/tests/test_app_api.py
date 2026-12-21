import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.fakes import VID, FakeLlm, FakeYouTube


@pytest.fixture
def llm() -> FakeLlm:
    return FakeLlm()


@pytest.fixture
def api(settings: Settings, llm: FakeLlm) -> Iterator[TestClient]:
    settings.ollama_model = "fake-model"
    with TestClient(create_app(settings, youtube=FakeYouTube(), llm=llm)) as client:
        yield client


def make_note(api: TestClient) -> int:
    video_id = api.post("/api/videos", json={"url": f"https://youtu.be/{VID}"}).json()["id"]
    api.post(f"/api/videos/{video_id}/transcript", json={})
    api.post(f"/api/videos/{video_id}/generate", json={"mode": "strict"})
    while api.app.state.worker.process_next():  # type: ignore[attr-defined]
        pass
    return video_id


def test_dashboard_is_empty_then_reflects_real_data(api: TestClient) -> None:
    empty = api.get("/api/dashboard").json()
    assert (empty["total_videos"], empty["total_notes"], empty["total_resources"]) == (0, 0, 0)
    assert empty["recent_notes"] == [] and empty["recent_activity"] == []

    make_note(api)
    stats = api.get("/api/dashboard").json()
    assert stats["total_videos"] == 1 and stats["total_notes"] == 1
    assert stats["total_resources"] == 1  # the one link spoken in the fake transcript
    assert stats["recent_videos"][0]["title"] == "Intro to embeddings"
    assert stats["recent_videos"][0]["has_transcript"] is True
    assert stats["recent_activity"][0]["status"] == "completed"
    assert stats["active_jobs"] == 0 and stats["failed_jobs"] == 0
    assert stats["current_job"] is None  # finished jobs are not shown as "current"
    assert stats["recent_notes"][0]["channel"] == "Study Channel"


def test_dashboard_counts_active_and_failed_jobs(api: TestClient, llm: FakeLlm) -> None:
    video_id = api.post("/api/videos", json={"url": f"https://youtu.be/{VID}"}).json()["id"]
    api.post(f"/api/videos/{video_id}/transcript", json={})
    api.post(f"/api/videos/{video_id}/generate", json={})
    running = api.get("/api/dashboard").json()
    assert running["active_jobs"] == 1
    assert running["current_job"]["status"] == "pending"
    assert running["current_job"]["video_title"] == "Intro to embeddings"
    llm.fail_with = RuntimeError("boom")
    while api.app.state.worker.process_next():  # type: ignore[attr-defined]
        pass
    stats = api.get("/api/dashboard").json()
    assert stats["active_jobs"] == 0 and stats["failed_jobs"] == 1
    assert stats["current_job"]["status"] == "failed"
    assert stats["current_job"]["error_message"]


def test_library_summary_has_card_fields_and_export_formats(api: TestClient) -> None:
    make_note(api)
    summary = api.get("/api/notes").json()[0]
    assert summary["channel"] == "Study Channel"
    assert summary["transcript_language"] == "en"
    assert summary["generation_mode"] == "strict"
    assert summary["exports"] == []
    api.get("/api/notes/1/export?format=md")
    api.get("/api/notes/1/export?format=docx")
    assert api.get("/api/notes").json()[0]["exports"] == ["docx", "md"]


def test_settings_roundtrip_persist_and_apply(api: TestClient, settings: Settings) -> None:
    current = api.get("/api/settings").json()
    assert current["ollama_reachable"] is True
    assert current["ollama_model"] == "fake-model" and current["model_installed"] is True

    updated = api.put(
        "/api/settings", json={"ollama_model": "other:latest", "chunk_target_words": 400}
    ).json()
    assert updated["ollama_model"] == "other:latest" and updated["chunk_target_words"] == 400
    assert updated["model_installed"] is False
    saved = json.loads((settings.data_dir / "settings.json").read_text())
    assert saved["ollama_model"] == "other:latest" and saved["chunk_target_words"] == 400
    assert settings.chunk_target_words == 400  # takes effect without a restart


def test_saved_settings_are_loaded_on_start(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    (settings.data_dir / "settings.json").write_text(json.dumps({"ollama_model": "saved:1b"}))
    with TestClient(create_app(settings, youtube=FakeYouTube(), llm=FakeLlm())) as client:
        assert client.get("/api/settings").json()["ollama_model"] == "saved:1b"


def test_damaged_settings_file_falls_back_to_defaults(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    (settings.data_dir / "settings.json").write_text("{not json")
    with TestClient(create_app(settings, youtube=FakeYouTube(), llm=FakeLlm())) as client:
        assert client.get("/api/settings").status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"ollama_num_ctx": 10},
        {"chunk_target_words": 50000},
        {"ollama_model": "bad model; rm -rf /"},
        {"chunk_overlap_segments": -1},
    ],
)
def test_settings_are_validated(api: TestClient, body: dict) -> None:
    assert api.put("/api/settings", json=body).status_code == 422


def test_settings_when_ollama_is_down(api: TestClient, llm: FakeLlm) -> None:
    from app.services.llm import OllamaUnavailableError

    def down() -> list[str]:
        raise OllamaUnavailableError("down")

    llm.list_models = down  # type: ignore[method-assign]
    body = api.get("/api/settings").json()
    assert body["ollama_reachable"] is False and body["model_installed"] is False
