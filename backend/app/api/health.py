from fastapi import APIRouter, Request

from app.core.config import Settings
from app.schemas.system import HealthResponse, SystemStatusResponse
from app.services import system_check

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Fast liveness check for the parts the app cannot run without."""
    settings: Settings = request.app.state.settings
    checks = {
        "database": system_check.check_database(request.app.state.engine),
        "data_dir": system_check.check_data_dir(settings.data_dir),
    }
    status = "ok" if all(c.ok for c in checks.values()) else "degraded"
    return HealthResponse(
        status=status, app=settings.app_name, version=settings.version, checks=checks
    )


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status(request: Request) -> SystemStatusResponse:
    """Optional external tools (used by later milestones)."""
    settings: Settings = request.app.state.settings
    return SystemStatusResponse(
        tools={
            "ffmpeg": system_check.check_ffmpeg(),
            "yt_dlp": system_check.check_python_package("yt-dlp", "yt_dlp"),
            "faster_whisper": system_check.check_python_package("faster-whisper", "faster_whisper"),
            "ollama": system_check.check_ollama(settings.ollama_host),
        }
    )
