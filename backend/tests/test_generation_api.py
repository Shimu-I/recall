import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.llm import OllamaUnavailableError
from tests.fakes import VID, FakeLlm, FakeYouTube


@pytest.fixture
def llm() -> FakeLlm:
    return FakeLlm()


@pytest.fixture
def api(settings: Settings, llm: FakeLlm) -> Iterator[TestClient]:
    settings.ollama_model = "fake-model"
    with TestClient(create_app(settings, youtube=FakeYouTube(), llm=llm)) as client:
        yield client


def video_with_transcript(api: TestClient) -> int:
    video_id = api.post("/api/videos", json={"url": f"https://youtu.be/{VID}"}).json()["id"]
    api.post(f"/api/videos/{video_id}/transcript", json={})
    return video_id


def run_worker(api: TestClient) -> None:
    while api.app.state.worker.process_next():  # type: ignore[attr-defined]
        pass


def generate(api: TestClient, video_id: int, **body):
    return api.post(f"/api/videos/{video_id}/generate", json=body)


def test_full_flow_produces_a_saved_note_and_resources(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    response = generate(api, video_id, mode="strict", detail="detailed")
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "pending" and job["params"]["mode"] == "strict"

    run_worker(api)
    done = api.get(f"/api/jobs/{job['id']}").json()
    assert done["status"] == "completed" and done["note_id"]

    note = api.get(f"/api/notes/{done['note_id']}").json()
    assert note["generation_mode"] == "strict" and note["model_name"] == "fake-model"
    assert note["content"]["sections"][0]["blocks"][0]["source_segments"]
    assert api.get("/api/notes").json()[0]["video_title"] == "Intro to embeddings"
    resources = api.get("/api/resources").json()
    assert [r["url"] for r in resources] == ["https://example.org/embeddings"]
    assert resources[0]["description"] is None  # never invented


def test_requires_transcript(api: TestClient) -> None:
    video_id = api.post("/api/videos", json={"url": f"https://youtu.be/{VID}"}).json()["id"]
    response = generate(api, video_id)
    assert response.status_code == 409 and response.json()["error"]["code"] == "no_transcript"


def test_missing_model_is_reported_before_queueing(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    response = generate(api, video_id, model="not-installed")
    assert response.status_code == 409
    assert "ollama pull not-installed" in response.json()["error"]["message"]
    assert api.get("/api/jobs").json() == []


def test_ollama_down_is_reported(api: TestClient, llm: FakeLlm) -> None:
    video_id = video_with_transcript(api)

    def boom() -> list[str]:
        raise OllamaUnavailableError("Ollama is not reachable.")

    llm.list_models = boom  # type: ignore[method-assign]
    assert generate(api, video_id).status_code == 503


def test_duplicate_active_job_is_rejected(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    assert generate(api, video_id).status_code == 202
    second = generate(api, video_id)
    assert second.status_code == 409 and second.json()["error"]["code"] == "job_already_active"


def test_cancel_pending_job_then_retry(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    job_id = generate(api, video_id).json()["id"]
    assert api.post(f"/api/jobs/{job_id}/cancel").json()["status"] == "cancelled"
    run_worker(api)
    assert api.get(f"/api/jobs/{job_id}").json()["status"] == "cancelled"
    assert api.post(f"/api/jobs/{job_id}/retry").json()["status"] == "pending"
    run_worker(api)
    assert api.get(f"/api/jobs/{job_id}").json()["status"] == "completed"


def test_cancel_running_job_stops_between_model_calls(api: TestClient, llm: FakeLlm) -> None:
    video_id = video_with_transcript(api)
    job_id = generate(api, video_id).json()["id"]
    llm.on_call = lambda n: api.post(f"/api/jobs/{job_id}/cancel") if n == 1 else None
    run_worker(api)
    assert api.get(f"/api/jobs/{job_id}").json()["status"] == "cancelled"
    assert len(llm.calls) == 1


def test_failure_keeps_progress_and_retry_resumes(api: TestClient, llm: FakeLlm) -> None:
    video_id = video_with_transcript(api)
    job_id = generate(api, video_id).json()["id"]
    llm.on_call = lambda n: (
        setattr(llm, "fail_with", OllamaUnavailableError("down")) if n == 2 else None
    )
    run_worker(api)
    failed = api.get(f"/api/jobs/{job_id}").json()
    assert failed["status"] == "failed" and failed["error_message"] == "down"
    assert "/" not in failed["error_message"]  # no paths leaked

    llm.fail_with, llm.on_call = None, None
    calls_before = len(llm.calls)
    api.post(f"/api/jobs/{job_id}/retry")
    run_worker(api)
    assert api.get(f"/api/jobs/{job_id}").json()["status"] == "completed"
    # extraction (call 1) was checkpointed, so only the section writes ran again
    retry_prompts = [c["system"] for c in llm.calls[calls_before:]]
    assert all("extract items" not in p for p in retry_prompts)


def test_interrupted_job_is_recovered_after_restart(api: TestClient, settings: Settings) -> None:
    video_id = video_with_transcript(api)
    job_id = generate(api, video_id).json()["id"]
    from sqlalchemy import update

    from app.models import Job

    with api.app.state.session_factory() as session:  # type: ignore[attr-defined]
        session.execute(update(Job).values(status="generating_notes"))
        session.commit()
    with TestClient(create_app(settings, youtube=FakeYouTube(), llm=FakeLlm())) as restarted:
        assert restarted.get(f"/api/jobs/{job_id}").json()["status"] == "pending"


def test_edit_note_and_delete(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    note = api.get("/api/notes").json()[0]
    content = api.get(f"/api/notes/{note['id']}").json()["content"]
    content["sections"][0]["blocks"][0]["text"] = "Edited by hand."
    updated = api.put(f"/api/notes/{note['id']}", json={"content": content}).json()
    assert updated["content"]["sections"][0]["blocks"][0]["text"] == "Edited by hand."
    bad = api.put(f"/api/notes/{note['id']}", json={"content": {"sections": []}})
    assert bad.status_code == 422
    assert api.delete(f"/api/notes/{note['id']}").status_code == 204
    assert api.get(f"/api/notes/{note['id']}").status_code == 404


def test_deleting_video_removes_notes_and_jobs(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    api.delete(f"/api/videos/{video_id}")
    assert api.get("/api/notes").json() == [] and api.get("/api/jobs").json() == []
    assert api.get("/api/resources").json() == []


def test_job_params_are_valid_json(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    job = generate(api, video_id, detail="concise").json()
    assert json.loads(json.dumps(job["params"]))["detail"] == "concise"


def test_notes_are_verified_after_generation(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    note = api.get("/api/notes/1").json()
    assert note["verification_status"] == "verified"
    summary = note["content"]["verification"]
    assert summary["needs_review"] == 0 and summary["second_pass_used"] is False
    assert all(r["verified"] for r in note["content"]["resources"])


def test_hallucinated_block_is_flagged_not_hidden(api: TestClient, llm: FakeLlm) -> None:
    llm.hallucinate = True
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    note = api.get("/api/notes/1").json()
    assert note["verification_status"] == "needs_review"
    flagged = [
        b
        for s in note["content"]["sections"]
        for b in s["blocks"]
        if b["verification_status"] == "needs_review"
    ]
    assert flagged
    joined = " ".join(n for b in flagged for n in b["verification_notes"])
    assert "500" in joined and "made-up.dev" in joined


def test_second_pass_runs_only_when_requested(api: TestClient, llm: FakeLlm) -> None:
    llm.check_supported = False
    video_id = video_with_transcript(api)
    generate(api, video_id, llm_verification=True)
    run_worker(api)
    note = api.get("/api/notes/1").json()
    assert note["content"]["verification"]["second_pass_used"] is True
    assert note["verification_status"] == "needs_review"
    assert any("fact checker" in c["system"] for c in llm.calls)


def test_source_segments_endpoint_and_reverify_after_edit(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    segments = api.get("/api/notes/1/segments").json()
    assert segments[0]["text"].startswith("Welcome") and segments[0]["timestamp_url"]

    content = api.get("/api/notes/1").json()["content"]
    content["sections"][0]["blocks"][0]["text"] = "Embeddings need 99 GPUs."
    api.put("/api/notes/1", json={"content": content})
    rechecked = api.post("/api/notes/1/verify").json()
    assert rechecked["verification_status"] == "needs_review"
    assert api.post("/api/notes/999/verify").status_code == 404


def test_export_all_formats_saves_files_and_records_them(
    api: TestClient, settings: Settings
) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    types = {
        "md": "text/markdown",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf",
    }
    for fmt, media in types.items():
        response = api.get(f"/api/notes/1/export?format={fmt}")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith(media)
        assert f"intro-to-embeddings-notes.{fmt}" in response.headers["content-disposition"]
        assert (
            settings.data_dir / "exports" / "note-1" / f"intro-to-embeddings-notes.{fmt}"
        ).exists()
    assert api.get("/api/notes/1/export?format=md").content.startswith(b"# Intro to embeddings")
    assert api.get("/api/notes/1/export?format=exe").status_code == 422
    assert api.get("/api/notes/999/export?format=md").status_code == 404

    from sqlalchemy import select

    from app.models import Export

    with api.app.state.session_factory() as session:  # type: ignore[attr-defined]
        assert len(session.scalars(select(Export)).all()) == 3  # re-exporting does not duplicate


def test_export_reflects_edits(api: TestClient) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    content = api.get("/api/notes/1").json()["content"]
    content["sections"][0]["blocks"][0]["text"] = "Hand edited sentence."
    api.put("/api/notes/1", json={"content": content})
    assert b"Hand edited sentence." in api.get("/api/notes/1/export?format=md").content


def test_deleting_note_or_video_removes_export_files(api: TestClient, settings: Settings) -> None:
    video_id = video_with_transcript(api)
    generate(api, video_id)
    run_worker(api)
    api.get("/api/notes/1/export?format=md")
    folder = settings.data_dir / "exports" / "note-1"
    assert folder.exists()
    api.delete(f"/api/videos/{video_id}")
    assert not folder.exists()
