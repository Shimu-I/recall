"""Environment checks. Error details are deliberately free of local filesystem paths."""

import importlib.util
import shutil
import subprocess
from pathlib import Path

import httpx
from sqlalchemy import Engine, text

from app.schemas.system import CheckResult


def check_database(engine: Engine) -> CheckResult:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return CheckResult(ok=True)
    except Exception:
        return CheckResult(ok=False, detail="Database is not reachable.")


def check_data_dir(data_dir: Path) -> CheckResult:
    if not data_dir.is_dir():
        return CheckResult(ok=False, detail="Data directory does not exist.")
    probe = data_dir / ".write_test"
    try:
        probe.write_text("ok")
        probe.unlink()
        return CheckResult(ok=True)
    except OSError:
        return CheckResult(ok=False, detail="Data directory is not writable.")


def check_ffmpeg() -> CheckResult:
    binary = shutil.which("ffmpeg")
    if binary is None:
        return CheckResult(ok=False, detail="ffmpeg not found on PATH.")
    try:
        out = subprocess.run(  # noqa: S603 - fixed argument list, no shell
            [binary, "-version"], capture_output=True, text=True, timeout=5, check=True
        ).stdout
        return CheckResult(ok=True, detail=out.splitlines()[0] if out else None)
    except (subprocess.SubprocessError, OSError):
        return CheckResult(ok=False, detail="ffmpeg is installed but could not be run.")


def check_python_package(name: str, module: str) -> CheckResult:
    if importlib.util.find_spec(module) is None:
        return CheckResult(ok=False, detail=f"{name} is not installed.")
    return CheckResult(ok=True)


def check_ollama(host: str) -> CheckResult:
    try:
        response = httpx.get(f"{host}/api/version", timeout=1.5)
        response.raise_for_status()
        version = response.json().get("version")
        return CheckResult(ok=True, detail=f"Ollama {version}" if version else None)
    except (httpx.HTTPError, ValueError):
        return CheckResult(ok=False, detail="Ollama is not running or not reachable.")
