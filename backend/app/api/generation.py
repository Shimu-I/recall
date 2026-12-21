from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.errors import RecallError
from app.database.session import get_db
from app.schemas.jobs import GenerateRequest, JobOut
from app.services import jobs as jobstore
from app.services import transcripts as store
from app.services.llm import LlmClient, ModelNotInstalledError, model_installed

router = APIRouter(tags=["generation"])
Db = Annotated[Session, Depends(get_db)]


class NoTranscriptError(RecallError):
    status_code = 409
    code = "no_transcript"


@router.post(
    "/videos/{video_id}/generate", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED
)
def generate_notes(video_id: int, body: GenerateRequest, request: Request, db: Db) -> JobOut:
    """Queue note generation. Returns immediately; poll GET /api/jobs/{id}."""
    video = store.get_video(db, video_id)
    if video.transcript is None:
        raise NoTranscriptError("Retrieve or provide a transcript before generating notes.")
    llm: LlmClient = request.app.state.llm
    model = body.model or request.app.state.settings.ollama_model
    if not model_installed(model, llm.list_models()):
        raise ModelNotInstalledError(
            f"Model '{model}' is not installed. Install it with: ollama pull {model}"
        )
    params = {
        "mode": body.mode,
        "detail": body.detail,
        "model": model,
        "include_description_links": body.include_description_links,
        "llm_verification": body.llm_verification,
    }
    job = jobstore.create_job(db, video.id, params)
    request.app.state.worker.wake()
    return jobstore.job_out(job)
