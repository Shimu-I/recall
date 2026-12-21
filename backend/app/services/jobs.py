"""Job and note persistence helpers shared by the API and the worker."""

import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import RecallError
from app.models import Export, Job, Note, Resource, Video
from app.schemas.jobs import JobOut, NoteOut, NoteSummary
from app.schemas.notes import NotesDocument

PENDING = "pending"
RUNNING_STATUSES = ("extracting_information", "generating_notes", "verifying_evidence", "exporting")
ACTIVE_STATUSES = (PENDING, *RUNNING_STATUSES)
RETRYABLE = ("failed", "cancelled")


class JobNotFoundError(RecallError):
    status_code = 404
    code = "job_not_found"


class NoteNotFoundError(RecallError):
    status_code = 404
    code = "note_not_found"


class DuplicateJobError(RecallError):
    status_code = 409
    code = "job_already_active"


class InvalidJobStateError(RecallError):
    status_code = 409
    code = "invalid_job_state"


def get_job(session: Session, job_id: int) -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise JobNotFoundError("Job not found.")
    return job


def create_job(session: Session, video_id: int, params: dict[str, object]) -> Job:
    active = session.scalar(
        select(Job).where(Job.video_id == video_id, Job.status.in_(ACTIVE_STATUSES))
    )
    if active is not None:
        raise DuplicateJobError(
            f"This video already has a job in progress (job {active.id}). "
            "Wait for it to finish or cancel it first."
        )
    job = Job(video_id=video_id, status=PENDING, params=json.dumps(params))
    session.add(job)
    session.commit()
    return job


def job_out(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        video_id=job.video_id,
        status=job.status,
        stage=job.stage,
        error_message=job.error_message,
        progress_current=job.progress_current,
        progress_total=job.progress_total,
        note_id=job.note_id,
        attempts=job.attempts,
        cancel_requested=job.cancel_requested,
        params=json.loads(job.params),
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def cancel_job(session: Session, job: Job) -> Job:
    if job.status == PENDING:
        job.status, job.stage = "cancelled", None
    elif job.status in RUNNING_STATUSES:
        job.cancel_requested = True  # honoured between model calls
    else:
        raise InvalidJobStateError("Only pending or running jobs can be cancelled.")
    session.commit()
    return job


def retry_job(session: Session, job: Job) -> Job:
    if job.status not in RETRYABLE:
        raise InvalidJobStateError("Only failed or cancelled jobs can be retried.")
    active = session.scalar(
        select(Job).where(
            Job.video_id == job.video_id, Job.id != job.id, Job.status.in_(ACTIVE_STATUSES)
        )
    )
    if active is not None:
        raise DuplicateJobError(f"This video already has a job in progress (job {active.id}).")
    job.status, job.stage = PENDING, None
    job.error_message, job.cancel_requested = None, False
    session.commit()  # checkpoint is kept, so finished steps are not repeated
    return job


def get_note(session: Session, note_id: int) -> Note:
    note = session.get(Note, note_id)
    if note is None:
        raise NoteNotFoundError("Note not found.")
    return note


def note_summary(session: Session, note: Note) -> NoteSummary:
    document = NotesDocument.model_validate_json(note.content_json)
    video = session.get(Video, note.video_id)
    formats = session.scalars(select(Export.format).where(Export.note_id == note.id)).all()
    return NoteSummary(
        id=note.id,
        video_id=note.video_id,
        video_title=document.metadata.video_title,
        channel=video.channel if video else None,
        thumbnail_url=video.thumbnail_url if video else None,
        video_url=document.metadata.video_url,
        transcript_language=document.metadata.transcript_language,
        generation_mode=note.generation_mode,
        detail_level=note.detail_level,
        model_name=note.model_name,
        prompt_version=note.prompt_version,
        verification_status=note.verification_status,
        exports=sorted(formats),
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def note_out(session: Session, note: Note) -> NoteOut:
    document = NotesDocument.model_validate_json(note.content_json)
    summary = note_summary(session, note)
    return NoteOut(**summary.model_dump(), content=document)


def save_note(session: Session, *, video_id: int, document: NotesDocument) -> Note:
    meta = document.metadata
    note = Note(
        video_id=video_id,
        generation_mode=meta.mode,
        detail_level=meta.detail,
        content_json=document.model_dump_json(),
        verification_status=document.verification_status,
        model_name=meta.model,
        prompt_version=meta.prompt_version,
    )
    session.add(note)
    session.flush()
    for entry in document.resources:
        session.add(
            Resource(
                video_id=video_id,
                note_id=note.id,
                name=entry.name,
                url=entry.url,
                description=entry.description,
                source_type=entry.source,
                timestamp_seconds=entry.timestamp_seconds,
                source_segment_index=entry.source_segment,
            )
        )
    session.commit()
    return note


def touch(note: Note) -> None:
    note.updated_at = datetime.now(UTC)
