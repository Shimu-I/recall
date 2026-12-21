from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Note, Resource
from app.schemas.jobs import NoteOut, NoteSummary, NoteUpdate, ResourceOut
from app.schemas.notes import NotesDocument
from app.schemas.video import SegmentOut
from app.services import jobs as jobstore
from app.services import transcripts as store
from app.services.exporter import export_note, remove_export_files
from app.services.notes.chunking import Seg
from app.services.verification import verify_document

router = APIRouter(tags=["notes"])
Db = Annotated[Session, Depends(get_db)]


@router.get("/notes", response_model=list[NoteSummary])
def list_notes(db: Db) -> list[NoteSummary]:
    notes = db.scalars(select(Note).order_by(Note.created_at.desc()))
    return [jobstore.note_summary(db, n) for n in notes]


@router.get("/notes/{note_id}", response_model=NoteOut)
def get_note(note_id: int, db: Db) -> NoteOut:
    return jobstore.note_out(db, jobstore.get_note(db, note_id))


@router.put("/notes/{note_id}", response_model=NoteOut)
def update_note(note_id: int, body: NoteUpdate, db: Db) -> NoteOut:
    note = jobstore.get_note(db, note_id)
    note.content_json = body.content.model_dump_json()
    note.verification_status = body.content.verification_status
    note.markdown_content = None  # re-rendered on export
    jobstore.touch(note)
    db.commit()
    return jobstore.note_out(db, note)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, request: Request, db: Db) -> Response:
    db.delete(jobstore.get_note(db, note_id))
    db.commit()
    remove_export_files(request.app.state.settings, [note_id])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/resources", response_model=list[ResourceOut])
def list_resources(db: Db) -> list[ResourceOut]:
    rows = db.scalars(select(Resource).order_by(Resource.id.desc()).limit(1000))
    return [ResourceOut.model_validate(r, from_attributes=True) for r in rows]


def _segments(note: Note, db: Session) -> tuple[list[Seg], str | None]:
    video = store.get_video(db, note.video_id)
    transcript = video.transcript
    if transcript is None:
        return [], video.description
    return (
        [Seg(s.segment_index, s.text, s.start_seconds, s.end_seconds) for s in transcript.segments],
        video.description,
    )


@router.get("/notes/{note_id}/segments", response_model=list[SegmentOut])
def note_source_segments(note_id: int, db: Db) -> list[SegmentOut]:
    """The original transcript behind a note, for side-by-side checking."""
    note = jobstore.get_note(db, note_id)
    video = store.get_video(db, note.video_id)
    if video.transcript is None:
        return []
    return store.transcript_out(video, video.transcript).segments


@router.post("/notes/{note_id}/verify", response_model=NoteOut)
def reverify_note(note_id: int, db: Db) -> NoteOut:
    """Re-run the deterministic evidence checks, e.g. after editing a note."""
    note = jobstore.get_note(db, note_id)
    segments, description = _segments(note, db)
    document = NotesDocument.model_validate_json(note.content_json)
    checked = verify_document(document, segments, description)
    note.content_json = checked.model_dump_json()
    note.verification_status = checked.verification_status
    jobstore.touch(note)
    db.commit()
    return jobstore.note_out(db, note)


@router.get("/notes/{note_id}/export")
def export(
    note_id: int,
    request: Request,
    db: Db,
    format: Literal["md", "docx", "pdf"] = "md",  # noqa: A002 - public query parameter name
) -> FileResponse:
    """Render the note's current content as Markdown, DOCX or PDF and download it."""
    note = jobstore.get_note(db, note_id)
    result = export_note(db, note, format, request.app.state.settings)
    return FileResponse(result.path, media_type=result.media_type, filename=result.filename)
