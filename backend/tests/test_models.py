import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Video


def test_video_roundtrip_and_unique_youtube_id(client: TestClient) -> None:
    factory = client.app.state.session_factory  # type: ignore[attr-defined]
    with factory() as session:
        session: Session
        session.add(Video(youtube_video_id="dQw4w9WgXcQ", url="https://youtu.be/dQw4w9WgXcQ"))
        session.commit()
        saved = session.query(Video).one()
        assert saved.created_at is not None
        session.add(Video(youtube_video_id="dQw4w9WgXcQ", url="https://youtu.be/dQw4w9WgXcQ"))
        with pytest.raises(IntegrityError):
            session.commit()
