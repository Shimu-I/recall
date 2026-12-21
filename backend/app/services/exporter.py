"""Render a stored note to a file in the managed data directory and record it."""

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Export, Note
from app.schemas.notes import NotesDocument
from app.services.export import (
    ExportError,
    render_docx,
    render_markdown,
    render_pdf,
    safe_filename,
)

MEDIA_TYPES = {
    "md": "text/markdown; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


@dataclass(frozen=True)
class ExportedFile:
    path: Path
    filename: str
    media_type: str


def export_dir(settings: Settings, note_id: int) -> Path:
    return settings.data_dir / "exports" / f"note-{note_id}"


def remove_export_files(settings: Settings, note_ids: list[int]) -> None:
    for note_id in note_ids:
        shutil.rmtree(export_dir(settings, note_id), ignore_errors=True)


def export_note(session: Session, note: Note, fmt: str, settings: Settings) -> ExportedFile:
    """Always renders from the current stored content, so edits are included."""
    document = NotesDocument.model_validate_json(note.content_json)
    markdown = render_markdown(document)
    if fmt == "md":
        data = markdown.encode("utf-8")
    elif fmt == "docx":
        data = render_docx(document)
    elif fmt == "pdf":
        data = render_pdf(document)
    else:  # pragma: no cover - the API restricts formats
        raise ExportError("Unsupported export format.")

    filename = f"{safe_filename(document.metadata.video_title)}.{fmt}"
    directory = export_dir(settings, note.id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    # Write to a temp file first so a failure never leaves a truncated export behind.
    fd, tmp_name = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, target)
    except OSError as exc:
        Path(tmp_name).unlink(missing_ok=True)
        raise ExportError("The export file could not be saved. Check free disk space.") from exc

    relative = str(target.relative_to(settings.data_dir))
    record = session.scalar(select(Export).where(Export.note_id == note.id, Export.format == fmt))
    if record is None:
        session.add(Export(note_id=note.id, format=fmt, file_path=relative))
    else:
        record.file_path = relative
    note.markdown_content = markdown
    session.commit()
    return ExportedFile(target, filename, MEDIA_TYPES[fmt])
