"""User-adjustable settings, saved to <data dir>/settings.json and applied over the defaults."""

import json
from pathlib import Path

from app.core.config import Settings

EDITABLE = (
    "ollama_model",
    "ollama_num_ctx",
    "ollama_max_output_tokens",
    "chunk_target_words",
    "chunk_overlap_segments",
)


def _path(settings: Settings) -> Path:
    return settings.data_dir / "settings.json"


def load_overrides(settings: Settings) -> None:
    """Apply saved values. A missing or damaged file just means defaults are used."""
    try:
        saved = json.loads(_path(settings).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(saved, dict):
        return
    for key in EDITABLE:
        if key in saved:
            try:
                setattr(settings, key, saved[key])
            except (TypeError, ValueError):
                continue


def save_overrides(settings: Settings, changes: dict[str, object]) -> None:
    for key, value in changes.items():
        setattr(settings, key, value)
    payload = {key: getattr(settings, key) for key in EDITABLE}
    path = _path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)
