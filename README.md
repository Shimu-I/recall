# Recall

Local-first tool that turns YouTube videos into source-faithful study notes.

> *Preserve what the speaker teaches. Improve how the information is organized. Never invent what the speaker did not say.*

**Status: early development — Milestone 1 (foundation) only.** There is no transcript or note generation yet.

## Currently available
- FastAPI backend with SQLite (Alembic migrations), health check and system status endpoints
- React + TypeScript + Tailwind frontend shell with the six main pages (only Dashboard is functional)
- Dashboard shows real backend/database status and whether FFmpeg, yt-dlp, faster-whisper and Ollama are available

## Under development
Transcript retrieval (Milestone 2), then LLM note generation, verification, export, full UI, background jobs. See `docs/development.md`.

## Long-term possibilities
See `docs/roadmap.md`. Nothing there is implemented.

## Quick start (Ubuntu)
Requires Python 3.12+, Node.js 22+, FFmpeg.
```bash
./scripts/setup.sh   # venv + dependencies
./scripts/dev.sh     # backend :8000, frontend :5173
./scripts/test.sh    # lint + all tests
```
Open http://localhost:5173. API docs: http://127.0.0.1:8000/docs.
