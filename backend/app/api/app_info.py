from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import RecallError
from app.database.session import get_db
from app.models import Job, Note, Resource, Video
from app.schemas.app import (
    DashboardCurrentJob,
    DashboardJob,
    DashboardNote,
    DashboardStats,
    DashboardVideo,
    SettingsOut,
    SettingsUpdate,
)
from app.services import jobs as jobstore
from app.services import user_settings
from app.services.llm import LlmClient, model_installed

router = APIRouter(tags=["app"])
Db = Annotated[Session, Depends(get_db)]


def _count(db: Session, model: type) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: Db) -> DashboardStats:
    """Real counts from the database (nothing hard-coded)."""
    all_videos = {v.id: v for v in db.scalars(select(Video))}
    titles = {vid: v.title for vid, v in all_videos.items()}
    videos = db.scalars(select(Video).order_by(Video.created_at.desc()).limit(5)).all()
    notes = db.scalars(select(Note).order_by(Note.created_at.desc()).limit(5)).all()
    jobs = db.scalars(select(Job).order_by(Job.updated_at.desc()).limit(8)).all()
    latest = db.scalars(select(Job).order_by(Job.id.desc()).limit(1)).first()
    current = None
    if latest is not None and (
        latest.status in jobstore.ACTIVE_STATUSES or latest.status == "failed"
    ):
        video = all_videos.get(latest.video_id)
        current = DashboardCurrentJob(
            id=latest.id,
            video_id=latest.video_id,
            video_title=video.title if video else None,
            channel=video.channel if video else None,
            thumbnail_url=video.thumbnail_url if video else None,
            status=latest.status,
            stage=latest.stage,
            progress_current=latest.progress_current,
            progress_total=latest.progress_total,
            error_message=latest.error_message,
        )
    return DashboardStats(
        total_videos=_count(db, Video),
        total_notes=_count(db, Note),
        total_resources=_count(db, Resource),
        active_jobs=int(
            db.scalar(
                select(func.count())
                .select_from(Job)
                .where(Job.status.in_(jobstore.ACTIVE_STATUSES))
            )
            or 0
        ),
        failed_jobs=int(
            db.scalar(select(func.count()).select_from(Job).where(Job.status == "failed")) or 0
        ),
        current_job=current,
        recent_videos=[
            DashboardVideo(
                id=v.id,
                title=v.title,
                channel=v.channel,
                thumbnail_url=v.thumbnail_url,
                has_transcript=v.transcript is not None,
                created_at=v.created_at,
            )
            for v in videos
        ],
        recent_notes=[
            DashboardNote(
                id=n.id,
                video_title=titles.get(n.video_id),
                channel=all_videos[n.video_id].channel if n.video_id in all_videos else None,
                thumbnail_url=all_videos[n.video_id].thumbnail_url
                if n.video_id in all_videos
                else None,
                verification_status=n.verification_status,
                created_at=n.created_at,
            )
            for n in notes
        ],
        recent_activity=[
            DashboardJob(
                id=j.id,
                video_title=titles.get(j.video_id),
                status=j.status,
                stage=j.stage,
                updated_at=j.updated_at,
            )
            for j in jobs
        ],
    )


def _settings_out(request: Request) -> SettingsOut:
    settings = request.app.state.settings
    llm: LlmClient = request.app.state.llm
    try:
        installed = llm.list_models()
        reachable = True
    except RecallError:
        installed, reachable = [], False
    return SettingsOut(
        ollama_model=settings.ollama_model,
        ollama_num_ctx=settings.ollama_num_ctx,
        ollama_max_output_tokens=settings.ollama_max_output_tokens,
        chunk_target_words=settings.chunk_target_words,
        chunk_overlap_segments=settings.chunk_overlap_segments,
        ollama_reachable=reachable,
        installed_models=installed,
        model_installed=reachable and model_installed(settings.ollama_model, installed),
    )


@router.get("/settings", response_model=SettingsOut)
def get_settings(request: Request) -> SettingsOut:
    return _settings_out(request)


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate, request: Request) -> SettingsOut:
    changes = body.model_dump(exclude_none=True)
    user_settings.save_overrides(request.app.state.settings, changes)
    return _settings_out(request)
