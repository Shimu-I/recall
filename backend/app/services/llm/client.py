"""Ollama client. All LLM traffic stays on the local machine."""

from typing import Any, Protocol

import httpx

from app.core.config import Settings
from app.core.errors import RecallError
from app.services.llm.errors import (
    InsufficientMemoryError,
    LlmTimeoutError,
    ModelNotInstalledError,
    OllamaUnavailableError,
)


class LlmClient(Protocol):
    def list_models(self) -> list[str]: ...
    def chat_json(self, *, model: str, system: str, user: str, schema: dict[str, Any]) -> str: ...


def model_installed(requested: str, installed: list[str]) -> bool:
    names = {n.lower() for n in installed}
    want = requested.lower()
    return want in names or (":" not in want and f"{want}:latest" in names)


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings  # read on every call so Settings-page changes apply at once

    def _http(self, timeout: float) -> httpx.Client:
        return httpx.Client(base_url=self._settings.ollama_host.rstrip("/"), timeout=timeout)

    def list_models(self) -> list[str]:
        try:
            with self._http(10) as http:
                response = http.get("/api/tags")
                response.raise_for_status()
                return [m["name"] for m in response.json().get("models", [])]
        except httpx.HTTPError as exc:
            raise OllamaUnavailableError(
                "Ollama is not reachable. Start it with `ollama serve` and try again."
            ) from exc

    def chat_json(self, *, model: str, system: str, user: str, schema: dict[str, Any]) -> str:
        payload = {
            "model": model,
            "stream": False,
            "format": schema,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "options": {
                "temperature": 0,
                "seed": 0,
                "num_ctx": self._settings.ollama_num_ctx,
                "num_predict": self._settings.ollama_max_output_tokens,
            },
        }
        try:
            with self._http(self._settings.ollama_timeout_seconds) as http:
                response = http.post("/api/chat", json=payload)
        except httpx.ConnectError as exc:
            raise OllamaUnavailableError(
                "Ollama is not reachable. Start it with `ollama serve` and try again."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LlmTimeoutError(
                "The model took too long to respond. Try a smaller model or a shorter video."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaUnavailableError("The connection to Ollama failed.") from exc

        if response.status_code == 404:
            raise ModelNotInstalledError(
                f"Model '{model}' is not installed. Install it with: ollama pull {model}"
            )
        if response.status_code >= 400:
            detail = response.text.lower()
            if "memory" in detail:
                raise InsufficientMemoryError(
                    f"Model '{model}' needs more memory than is available. Choose a smaller model."
                )
            raise RecallError(f"Ollama returned an error (HTTP {response.status_code}).")
        try:
            return str(response.json()["message"]["content"])
        except (KeyError, ValueError) as exc:
            raise RecallError("Ollama returned an unexpected response.") from exc
