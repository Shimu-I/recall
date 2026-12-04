# Architecture (Milestone 1)

```mermaid
flowchart LR
  UI[React + Vite frontend] -- /api proxy --> API[FastAPI backend]
  API --> DB[(SQLite via SQLAlchemy + Alembic)]
  API --> FS[data/ directory]
  API -. later milestones .-> YT[yt-dlp / FFmpeg / faster-whisper]
  API -. later milestones .-> OL[Ollama]
```

- `create_app(settings)` factory: tests build isolated apps with a temp data directory.
- Migrations run automatically on startup; the schema is owned by Alembic, not `create_all`.
- Errors go through central handlers that never return stack traces or local paths.
- Backend packages `services/{youtube,transcription,llm,extraction,verification,export}` exist as empty modules, to be filled milestone by milestone.
