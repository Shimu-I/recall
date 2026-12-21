from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Note, Video
from app.schemas.video import (
    CaptionOption,
    TranscriptFetch,
    TranscriptOut,
    TranscriptUpload,
    VideoOut,
    VideoSubmit,
)
from app.services import transcripts as store
from app.services.exporter import remove_export_files
from app.services.youtube import (
    NoCaptionsError,
    Segment,
    YouTubeClient,
    looks_like_subtitles,
    parse_plain_text,
    parse_subtitles,
    parse_youtube_url,
    select_track,
)

router = APIRouter(prefix="/videos", tags=["videos"])
Db = Annotated[Session, Depends(get_db)]


def get_youtube(request: Request) -> YouTubeClient:
    client: YouTubeClient = request.app.state.youtube
    return client


Yt = Annotated[YouTubeClient, Depends(get_youtube)]


@router.post("", response_model=VideoOut)
def submit_video(body: VideoSubmit, response: Response, db: Db, youtube: Yt) -> VideoOut:
    """Validate a URL, fetch metadata and list available caption languages."""
    parsed = parse_youtube_url(body.url)
    info = youtube.get_info(parsed.video_id)
    video, created = store.upsert_video(db, info)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    captions = [
        CaptionOption(language=c.language, source=c.source, name=c.name) for c in info.captions
    ]
    return store.video_out(video, captions)


@router.get("", response_model=list[VideoOut])
def list_videos(db: Db) -> list[VideoOut]:
    videos = db.scalars(select(Video).order_by(Video.created_at.desc())).all()
    return [store.video_out(v) for v in videos]


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: int, db: Db) -> VideoOut:
    return store.video_out(store.get_video(db, video_id))


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(video_id: int, request: Request, db: Db) -> Response:
    video = store.get_video(db, video_id)
    note_ids = list(db.scalars(select(Note.id).where(Note.video_id == video.id)))
    db.delete(video)
    db.commit()
    remove_export_files(request.app.state.settings, note_ids)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{video_id}/transcript", response_model=TranscriptOut)
def fetch_transcript(video_id: int, body: TranscriptFetch, db: Db, youtube: Yt) -> TranscriptOut:
    """Retrieve existing YouTube captions (manual first, then auto-generated)."""
    video = store.get_video(db, video_id)
    info = youtube.get_info(video.youtube_video_id)
    track = select_track(info.captions, body.language, info.language or video.language)
    if track is None:
        wanted = f" in '{body.language}'" if body.language else ""
        raise NoCaptionsError(
            f"No usable YouTube captions were found{wanted}. You can paste or upload a "
            "transcript instead. Local speech-to-text arrives in a later milestone."
        )
    raw = youtube.download_subtitle(track)
    segments = parse_subtitles(raw)
    transcript = store.replace_transcript(
        db,
        video,
        original_text=raw,
        segments=segments,
        method="youtube_manual" if track.source == "manual" else "youtube_auto",
        language=track.language.removesuffix("-orig"),
    )
    return store.transcript_out(video, transcript)


@router.post("/{video_id}/transcript/upload", response_model=TranscriptOut)
def upload_transcript(video_id: int, body: TranscriptUpload, db: Db) -> TranscriptOut:
    """Provide a transcript manually (SRT, VTT or plain text)."""
    video = store.get_video(db, video_id)
    fmt = body.format
    if fmt == "auto":
        fmt = "vtt" if looks_like_subtitles(body.content) else "text"
    segments: list[Segment] = (
        parse_subtitles(body.content) if fmt in {"srt", "vtt"} else parse_plain_text(body.content)
    )
    transcript = store.replace_transcript(
        db,
        video,
        original_text=body.content,
        segments=segments,
        method="user",
        language=body.language,
    )
    return store.transcript_out(video, transcript)


@router.get("/{video_id}/transcript", response_model=TranscriptOut)
def get_transcript(video_id: int, db: Db) -> TranscriptOut:
    video = store.get_video(db, video_id)
    if video.transcript is None:
        raise store.TranscriptNotFoundError("This video has no transcript yet.")
    return store.transcript_out(video, video.transcript)
