"""SQLite-backed job worker: one job at a time, resumable, cancellable between model calls."""

import json
import logging
import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import RecallError
from app.models import Job, Transcript, Video
from app.schemas.notes import NotesDocument
from app.services import jobs as jobstore
from app.services.llm import LlmClient
from app.services.notes.chunking import Seg
from app.services.notes.pipeline import (
    GenerationParams,
    Hooks,
    JobCancelledError,
    NotesPipeline,
    SourceInfo,
)
from app.services.verification import make_llm_check, verify_document

logger = logging.getLogger("recall.worker")


class JobWorker:
    def __init__(
        self, session_factory: sessionmaker[Session], llm: LlmClient, settings: Settings
    ) -> None:
        self._sessions = session_factory
        self._llm = llm
        self._settings = settings
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ---- lifecycle ----
    def recover(self) -> int:
        """Jobs interrupted by a restart go back to the queue; their checkpoint is kept."""
        with self._sessions() as session:
            stuck = session.scalars(
                select(Job).where(Job.status.in_(jobstore.RUNNING_STATUSES))
            ).all()
            for job in stuck:
                job.status, job.stage = jobstore.PENDING, None
            session.commit()
            return len(stuck)

    def start(self) -> None:
        self.recover()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="recall-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=5)

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                worked = self.process_next()
            except Exception:  # keep the worker alive whatever happens
                logger.exception("Worker loop error")
                worked = False
            if not worked:
                self._wake.wait(self._settings.worker_poll_seconds)
                self._wake.clear()

    # ---- processing ----
    def process_next(self) -> bool:
        with self._sessions() as session:
            job = session.scalar(
                select(Job).where(Job.status == jobstore.PENDING).order_by(Job.id).limit(1)
            )
            if job is None:
                return False
            job.status, job.stage = "extracting_information", "Starting"
            job.attempts += 1
            session.commit()
            job_id = job.id
        self._run(job_id)
        return True

    def _update(self, job_id: int, **fields: Any) -> None:
        with self._sessions() as session:
            job = session.get(Job, job_id)
            if job is not None:
                for key, value in fields.items():
                    setattr(job, key, value)
                session.commit()

    def _run(self, job_id: int) -> None:
        try:
            self._execute(job_id)
        except JobCancelledError:
            self._update(job_id, status="cancelled", stage=None, cancel_requested=False)
        except RecallError as exc:
            self._update(job_id, status="failed", error_message=exc.message)
        except Exception:
            logger.exception("Job %s crashed", job_id)
            self._update(
                job_id,
                status="failed",
                error_message="Unexpected error while generating notes. See the backend log.",
            )

    def _execute(self, job_id: int) -> None:
        with self._sessions() as session:
            job = session.get(Job, job_id)
            assert job is not None
            video = session.get(Video, job.video_id)
            transcript = session.scalar(
                select(Transcript).where(Transcript.video_id == job.video_id)
            )
            if video is None or transcript is None:
                raise RecallError("The video or its transcript no longer exists.")
            raw_params = json.loads(job.params)
            checkpoint: dict[str, Any] = json.loads(job.checkpoint) if job.checkpoint else {}
            source = SourceInfo(
                video_title=video.title,
                channel=video.channel,
                video_url=video.url,
                youtube_video_id=video.youtube_video_id,
                duration_seconds=video.duration_seconds,
                description=video.description,
                transcript_language=transcript.language,
                transcript_source=transcript.acquisition_method,
            )
            segments = [
                Seg(s.segment_index, s.text, s.start_seconds, s.end_seconds)
                for s in transcript.segments
            ]
            video_id = video.id
            description = video.description

        params = GenerationParams(
            mode=raw_params["mode"],
            detail=raw_params["detail"],
            model=raw_params["model"],
            include_description_links=raw_params.get("include_description_links", False),
            llm_verification=raw_params.get("llm_verification", False),
        )

        def on_stage(stage: str, current: int | None, total: int | None) -> None:
            self._update(
                job_id,
                status=stage,
                stage=stage.replace("_", " ").capitalize(),
                progress_current=current,
                progress_total=total,
            )

        def save_checkpoint(data: dict[str, Any]) -> None:
            self._update(job_id, checkpoint=json.dumps(data))

        def is_cancelled() -> bool:
            with self._sessions() as session:
                job = session.get(Job, job_id)
                return bool(job and job.cancel_requested)

        hooks = Hooks(on_stage, save_checkpoint, is_cancelled)
        document = NotesPipeline(self._llm, self._settings).run(
            source=source, segments=segments, params=params, checkpoint=checkpoint, hooks=hooks
        )
        document = self.finalize(document, segments, description, params.llm_verification, on_stage)
        with self._sessions() as session:
            note = jobstore.save_note(session, video_id=video_id, document=document)
            job = session.get(Job, job_id)
            assert job is not None
            job.status, job.stage, job.note_id = "completed", "Done", note.id
            job.progress_current = job.progress_total = None
            session.commit()

    def finalize(
        self,
        document: NotesDocument,
        segments: list[Seg],
        description: str | None,
        llm_verification: bool,
        on_stage: Any,
    ) -> NotesDocument:
        """Evidence verification: deterministic checks, plus an optional second model pass."""
        on_stage("verifying_evidence", None, None)
        llm_check = make_llm_check(self._llm, document.metadata.model) if llm_verification else None
        return verify_document(document, segments, description, llm_check)
