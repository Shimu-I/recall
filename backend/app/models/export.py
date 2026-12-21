from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Export(Base):
    __tablename__ = "exports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    note_id: Mapped[int] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"), index=True)
    format: Mapped[str] = mapped_column(String(8))
    file_path: Mapped[str] = mapped_column(String(512))  # relative to the data directory
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
