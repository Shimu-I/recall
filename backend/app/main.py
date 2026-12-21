from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker

from app.api import app_info, generation, health, jobs, notes, videos
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.database.session import create_db_engine, run_migrations
from app.services.llm import LlmClient, OllamaClient
from app.services.user_settings import load_overrides
from app.services.youtube import YouTubeClient, YtDlpClient
from app.workers.worker import JobWorker


def create_app(
    settings: Settings | None = None,
    youtube: YouTubeClient | None = None,
    llm: LlmClient | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        for sub in ("database", "transcripts", "notes", "exports"):
            (settings.data_dir / sub).mkdir(parents=True, exist_ok=True)
        run_migrations(settings.database_url)
        engine = create_db_engine(settings.database_url)
        app.state.engine = engine
        app.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
        load_overrides(settings)
        app.state.worker = JobWorker(app.state.session_factory, app.state.llm, settings)
        if settings.worker_enabled:
            app.state.worker.start()
        else:
            app.state.worker.recover()
        yield
        app.state.worker.stop()
        engine.dispose()

    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)
    app.state.settings = settings
    app.state.youtube = youtube or YtDlpClient()
    app.state.llm = llm or OllamaClient(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(videos.router, prefix="/api")
    app.include_router(generation.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(app_info.router, prefix="/api")
    app.include_router(notes.router, prefix="/api")
    return app


app = create_app()
