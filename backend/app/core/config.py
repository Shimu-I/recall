"""Application settings, loaded from environment variables (prefix RECALL_) and an optional .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RECALL_",
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",
    )

    app_name: str = "Recall"
    version: str = "0.1.0"

    # Managed application data directory (database, transcripts, notes, exports).
    data_dir: Path = PROJECT_ROOT / "data"

    # Browser origins allowed to call the API (local development only by default).
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Local LLM server. Recall never downloads models itself: install one with `ollama pull`.
    ollama_host: str = "http://127.0.0.1:11434"
    # Default model, changeable per request and here. Pick one that fits 16 GB RAM, CPU only.
    ollama_model: str = "qwen2.5:3b-instruct"
    ollama_timeout_seconds: int = 900
    ollama_num_ctx: int = 4096
    ollama_max_output_tokens: int = 1500

    # Transcript chunking (words approximate tokens; keep chunks well below num_ctx).
    chunk_target_words: int = 600
    chunk_overlap_segments: int = 2

    # Background worker. One job at a time keeps CPU/RAM use predictable.
    worker_enabled: bool = True
    worker_poll_seconds: float = 1.0

    @property
    def database_dir(self) -> Path:
        return self.data_dir / "database"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_dir / 'recall.db'}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
