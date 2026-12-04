from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core.config import Settings


def test_health_ok(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["data_dir"]["ok"] is True


def test_health_does_not_leak_paths(client: TestClient, settings: Settings) -> None:
    assert str(settings.data_dir) not in client.get("/api/health").text


def test_system_status_reports_optional_tools(client: TestClient) -> None:
    tools = client.get("/api/system/status").json()["tools"]
    assert set(tools) == {"ffmpeg", "yt_dlp", "faster_whisper", "ollama"}
    # Ollama is not running in the test environment; absence must not be an error.
    assert tools["ollama"]["ok"] in (True, False)


def test_startup_runs_migrations_and_creates_data_dirs(
    client: TestClient, settings: Settings
) -> None:
    for sub in ("database", "transcripts", "notes", "exports"):
        assert (settings.data_dir / sub).is_dir()
    tables = inspect(client.app.state.engine).get_table_names()  # type: ignore[attr-defined]
    assert "videos" in tables
    assert "alembic_version" in tables


def test_unknown_route_returns_404_json(client: TestClient) -> None:
    assert client.get("/api/nope").status_code == 404


def test_cors_allows_dev_frontend(client: TestClient) -> None:
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
