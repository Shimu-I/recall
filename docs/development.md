# Development checklist

## Verified versions (checked 2026-12-04 against PyPI / npm)
| Package | Version | Note |
|---|---|---|
| Python / Node | 3.12.3 / 22.x | Test environment |
| FastAPI / Uvicorn | 0.165.1 / 0.55.0 | |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.4 | |
| SQLAlchemy / Alembic | 2.1.9 / 1.20.1 | |
| httpx / httpx2 (tests) | 0.29.0 / 2.17.1 | Starlette's TestClient now prefers `httpx2` |
| pytest / Ruff | 9.2.0 / 0.17.6 | |
| React / Vite / TypeScript | 19.3.1 / 8.4.1 / 7.0.2 | `tsc -b` works with TS 7 |
| Tailwind CSS | 4.3.5 | Via `@tailwindcss/vite` |
| Vitest / Testing Library | 5.1.2 / 16.3.3 | |
| Lucide React / React Router | 1.87.0 / 7.18.7 | |

Chosen for later milestones (not installed yet): yt-dlp 2026.11.23, faster-whisper 1.2.1 (official repo: SYSTRAN/faster-whisper), python-docx 1.2.0, ollama client 0.6.5.
**Open decision for Milestone 5:** WeasyPrint 70.0 needs Pango system libraries on Ubuntu; to be verified before committing to it.

## Milestone 1 — Foundation
- [x] Project structure, `.gitignore`, `.env.example`, setup/dev/test scripts
- [x] FastAPI app factory, settings, central error handling, CORS (localhost only)
- [x] SQLite + Alembic migration (`videos` table), runs on startup
- [x] `/api/health` and `/api/system/status` (never expose local paths)
- [x] React shell, six-page navigation, live status panel on Dashboard
- [x] Backend tests (7) and frontend tests (3) passing; typecheck and production build pass
- [x] Backend and frontend verified together through the Vite proxy
- [ ] Verified on the user's own machine (pending)
- [ ] Ollama integration tested (not part of Milestone 1; Ollama was not running in the test environment)

## Milestone 2 — YouTube transcript automation — not started
