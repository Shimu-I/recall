"""Persistence and presentation helpers for videos and transcripts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import RecallError
from app.models import Transcript, TranscriptSegment, Video
from app.schemas.video import SegmentOut, TranscriptOut, VideoOut
from app.services.youtube import Segment, VideoInfo, canonical_url, timestamp_url

PROVENANCE = {
    "youtube_manual": "YouTube manual captions",
    "youtube_auto": "YouTube auto-generated captions",
    "whisper": "Local Whisper transcription",
    "user": "User-provided transcript",
}
MIN_WORDS = 30


class VideoNotFoundError(RecallError):
    status_code = 404
    code = "video_not_found"


class TranscriptNotFoundError(RecallError):
    status_code = 404
    code = "transcript_not_found"


def get_video(session: Session, video_id: int) -> Video:
    video = session.get(Video, video_id)
    if video is None:
        raise VideoNotFoundError("Video not found.")
    return video


def upsert_video(session: Session, info: VideoInfo) -> tuple[Video, bool]:
    """Create the video, or refresh its metadata if it was already submitted."""
    video = session.scalar(select(Video).where(Video.youtube_video_id == info.video_id))
    created = video is None
    if video is None:
        video = Video(youtube_video_id=info.video_id, url=canonical_url(info.video_id))
        session.add(video)
    video.title = info.title
    video.channel = info.channel
    video.duration_seconds = info.duration_seconds
    video.thumbnail_url = info.thumbnail_url
    video.language = info.language
    video.description = info.description
    session.commit()
    return video, created


def replace_transcript(
    session: Session,
    video: Video,
    *,
    original_text: str,
    segments: list[Segment],
    method: str,
    language: str | None,
) -> Transcript:
    """Store a transcript, replacing any earlier one. The raw text is kept unmodified."""
    if video.transcript is not None:
        session.delete(video.transcript)
        session.flush()
    transcript = Transcript(
        video_id=video.id,
        original_text=original_text,
        cleaned_text="\n".join(s.text for s in segments),
        acquisition_method=method,
        language=language,
        segments=[
            TranscriptSegment(
                segment_index=i, text=s.text, start_seconds=s.start, end_seconds=s.end
            )
            for i, s in enumerate(segments)
        ],
    )
    session.add(transcript)
    session.commit()
    session.refresh(video)
    return transcript


def video_out(video: Video, captions: list | None = None) -> VideoOut:
    out = VideoOut.model_validate(video)
    out.has_transcript = video.transcript is not None
    out.captions = captions
    return out


def quality_warnings(transcript: Transcript) -> list[str]:
    warnings: list[str] = []
    words = len(transcript.cleaned_text.split())
    if words < MIN_WORDS:
        warnings.append(
            f"This transcript is very short ({words} words). It may be incomplete; "
            "review it before generating notes."
        )
    if transcript.acquisition_method == "youtube_auto":
        warnings.append(
            "Auto-generated captions can misspell technical terms. Review the transcript."
        )
    return warnings


def transcript_out(video: Video, transcript: Transcript) -> TranscriptOut:
    segments = [
        SegmentOut(
            index=s.segment_index,
            text=s.text,
            start_seconds=s.start_seconds,
            end_seconds=s.end_seconds,
            timestamp_url=(
                timestamp_url(video.youtube_video_id, s.start_seconds)
                if s.start_seconds is not None
                else None
            ),
        )
        for s in transcript.segments
    ]
    return TranscriptOut(
        id=transcript.id,
        video_id=transcript.video_id,
        acquisition_method=transcript.acquisition_method,
        provenance=PROVENANCE.get(transcript.acquisition_method, transcript.acquisition_method),
        language=transcript.language,
        created_at=transcript.created_at,
        segment_count=len(segments),
        has_timestamps=any(s.start_seconds is not None for s in transcript.segments),
        warnings=quality_warnings(transcript),
        segments=segments,
    )
