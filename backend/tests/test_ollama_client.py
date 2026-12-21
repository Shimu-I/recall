import httpx
import pytest

from app.core.config import Settings
from app.services.llm import (
    InsufficientMemoryError,
    LlmTimeoutError,
    ModelNotInstalledError,
    OllamaClient,
    OllamaUnavailableError,
    model_installed,
)


def client_with(handler: httpx.MockTransport, monkeypatch: pytest.MonkeyPatch) -> OllamaClient:
    client = OllamaClient(Settings())
    monkeypatch.setattr(
        client, "_http", lambda timeout: httpx.Client(transport=handler, base_url="http://x")
    )
    return client


def call(client: OllamaClient) -> str:
    return client.chat_json(model="m", system="s", user="u", schema={"type": "object"})


def test_success_returns_message_content(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = request.read().decode()
        assert '"temperature":0' in body.replace(" ", "")
        return httpx.Response(200, json={"message": {"content": '{"a": 1}'}})

    assert call(client_with(httpx.MockTransport(handler), monkeypatch)) == '{"a": 1}'


def test_missing_model_gives_pull_command(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(lambda r: httpx.Response(404, json={"error": "not found"}))
    with pytest.raises(ModelNotInstalledError) as info:
        call(client_with(transport, monkeypatch))
    assert "ollama pull m" in info.value.message


def test_out_of_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(
        lambda r: httpx.Response(500, text="model requires more system memory")
    )
    with pytest.raises(InsufficientMemoryError):
        call(client_with(transport, monkeypatch))


def test_not_running_and_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    with pytest.raises(OllamaUnavailableError):
        call(client_with(httpx.MockTransport(refuse), monkeypatch))
    with pytest.raises(LlmTimeoutError):
        call(client_with(httpx.MockTransport(slow), monkeypatch))


def test_list_models_and_matching(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(
        lambda r: httpx.Response(
            200, json={"models": [{"name": "qwen2.5:3b-instruct"}, {"name": "phi:latest"}]}
        )
    )
    installed = client_with(transport, monkeypatch).list_models()
    assert model_installed("qwen2.5:3b-instruct", installed)
    assert model_installed("phi", installed)
    assert not model_installed("llama3", installed)
