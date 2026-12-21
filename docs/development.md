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

## Milestone 2 — YouTube transcript automation
- [x] URL validation (watch, youtu.be, Shorts, embed, live); only YouTube hosts accepted; playlist-only links rejected with guidance
- [x] yt-dlp 2026.12.12 metadata + caption track discovery (no video/audio download)
- [x] Caption choice: preferred language, then manual before auto-generated; machine translations are never chosen silently
- [x] WebVTT/SRT parsing with timestamps preserved; markup stripped; rolling auto-caption duplicates collapsed; raw file stored untouched
- [x] Manual fallback: paste or upload plain text, .srt or .vtt
- [x] `transcripts` / `transcript_segments` tables (migration 0002), one transcript per video, replaced on re-fetch
- [x] API: `POST /api/videos`, `GET /api/videos[/{id}]`, `DELETE /api/videos/{id}`, `POST|GET /api/videos/{id}/transcript`, `POST /api/videos/{id}/transcript/upload`
- [x] Generate Notes page: URL input, metadata card, language choice, provenance label, transcript preview with clickable timestamps
- [x] Backend tests (60) and frontend tests (5) passing; ruff, typecheck and production build pass
- [ ] **Verified against live YouTube on the user's machine (pending).** The build environment could not reach YouTube, so yt-dlp calls are covered by fake-client tests only
- Not in this milestone: Whisper fallback, resource extraction, transcript cleaning beyond parsing, background jobs (Milestone 7: lookups run inside the request for now)

## Milestone 3 — LLM integration (zip 005; includes the core of Milestone 7's job queue)
- [x] Ollama client (local only): model list, JSON-schema structured output, temperature 0, fixed seed; clear errors for Ollama not running, model not installed (shows `ollama pull`), out of memory, timeout
- [x] Default model `qwen2.5:3b-instruct` is a **suggestion, not tested here**; change with `RECALL_OLLAMA_MODEL` or per request. Recall never downloads models
- [x] Pipeline: chunk (configurable, overlap) -> extract per chunk -> group by topic (deterministic) -> write section blocks -> assemble. Section headings come from extracted topics
- [x] Pydantic schemas; invalid JSON retried up to 3 times with the error fed back; cited source IDs are checked against the segments the model was shown and invalid ones dropped
- [x] Two modes (Strict Extraction / Organized Study Notes) and three detail levels via versioned prompts (`PROMPT_VERSION = v1`)
- [x] Links extracted deterministically from the transcript (never generated); description links are opt-in and kept separate; no description text is ever invented
- [x] Tables `notes`, `resources`, `jobs` (migration 0003)
- [x] SQLite-backed job queue, one worker thread: persistent status/progress, cancel (between model calls), retry that resumes from a checkpoint, recovery of interrupted jobs on restart, duplicate-job prevention
- [x] API: `POST /api/videos/{id}/generate`, `GET /api/jobs[/{id}]`, `POST /api/jobs/{id}/cancel|retry`, `GET|PUT|DELETE /api/notes[/{id}]`, `GET /api/resources`
- [x] UI: mode/detail choice, live job status with cancel/retry, notes preview with timestamps and resource table
- [ ] **Verified with a real Ollama model on the user's machine (pending).** The build environment has no Ollama; the LLM is covered by fake-client tests only and output quality is unmeasured
- Known limit: a model call in progress cannot be interrupted, so cancel takes effect after it

## Milestone 4 — Evidence verification (zip 006)
- [x] Every note block carries cited transcript segment IDs, checked against the segments the model was shown
- [x] Deterministic checks per block against its cited segments: key-word coverage (stricter in Strict mode), numbers (spoken numbers matched), technical terms, invented URLs, uncertain markers, imprecise (neighbouring-segment) citations
- [x] Links: each resource URL must appear verbatim in its source segment or the description
- [x] Optional second-pass model check (`llm_verification`): can only add doubt, never clear a flag; unreadable replies are ignored
- [x] Notes get `verified` (all checks passed) or `needs_review`; flagged blocks show the reason. Wording in the UI says "automatic checks passed", never "proven"
- [x] API: `GET /api/notes/{id}/segments` (original transcript), `POST /api/notes/{id}/verify` (re-check after editing)
- [x] UI: per-block "Show source" with clickable timestamps, verification summary, Re-check button
- Limits: the checks are lexical heuristics. They miss subtle meaning changes (e.g. negation or swapped cause/effect) and can flag correct paraphrases. A human reading the source remains the final check
- [ ] Tuning thresholds on real model output (pending; belongs in the Milestone 8 evaluation)

## Milestone 5 — Export (zip 007)
- [x] Markdown, DOCX (python-docx 1.2.0) and PDF (WeasyPrint 70.0, HTML/CSS) rendered from the same stored `NotesDocument`; edits made in the app are included
- [x] Sapphire headings, light-blue callouts for definitions/highlights/examples, amber for warnings, tables with header rows, clickable links and video timestamps, topic/timestamp table, resource table
- [x] "Speaker emphasized" only for explicit emphasis; blocks flagged by verification carry a visible "Needs review" line in every format; resource descriptions are never invented
- [x] DOCX: header, footer "Page X of Y" fields, hyperlinks; PDF: page numbers, no external resource loading. Both checked visually and by automated tests (pypdf / python-docx reopen)
- [x] Safe ASCII filenames; atomic file writes under `data/exports/note-<id>/`; `exports` table (migration 0004); files removed when a note or video is deleted
- [x] API `GET /api/notes/{id}/export?format=md|docx|pdf`; UI checkboxes for one or several formats
- System requirement for PDF: `sudo apt install libpango-1.0-0 libpangoft2-1.0-0`
- [ ] Checked in Word and a PDF viewer on the user's machine (pending; layout was checked via LibreOffice and a PNG render here)

## Milestone 6 — Application interface (zip 008)
- [x] Dashboard: real counts (videos, notes, resources, active/failed jobs), recent notes/videos/activity, quick action, system status (`GET /api/dashboard`)
- [x] My Library: search, mode filter, sort, open, download MD/DOCX/PDF, reprocess with the note's own mode/detail, delete (transcript is kept)
- [x] Processing Queue: all jobs with live status, progress where measurable, cancel, retry (resumes), link to finished notes
- [x] Settings: model, context length, max output tokens, chunk size/overlap; saved to `data/settings.json`, applied without a restart; shows whether Ollama is running and the model installed (`GET|PUT /api/settings`)
- [x] Notes editor (`/library/:id`): section navigation with timestamps, resource list, edit headings/blocks/lists/tables, delete blocks, save then automatic re-check against the transcript, side-by-side original transcript panel, export controls
- [x] About page; library summaries now include channel, thumbnail, transcript language and exported formats
- [x] Backend tests 133, frontend tests 18, typecheck and production build pass
- [ ] **Not yet looked at in a real browser by the builder** (no browser available in the build environment): layout, spacing and responsiveness are checked by tests only. Please look through every page and report anything awkward
- Not in this milestone: Whisper fallback, evaluation, final README polish (Milestone 8), screenshots

## Dashboard redesign (patch 009)
- [x] New violet design: minimal hero ("Paste a video. Keep the notes."), link box with Start, totals strip, Recent Notes table with status pills and a row menu, expandable system status, "Local · Offline ready" pill in the sidebar
- [x] States: first-time empty, running job (real progress when measurable, otherwise an indeterminate bar with no invented percentage), failed job with reason and Retry
- [x] Start sends the link to Generate Notes, which looks the video up automatically
- [x] Responsive: sidebar becomes a menu button on narrow screens; rows show status icons only
- [x] Checked in a real browser (Chromium via Playwright) with mocked API data for all states and a phone-width screen. The mockup's "JS" avatar is not built: Recall has no user accounts
- The UI palette is violet; exported DOCX/PDF documents keep their sapphire-blue styling

## Continuous integration (patch 010)
- [x] `.github/workflows/ci.yml`: on every push to `main` and every pull request, GitHub Actions runs backend `ruff check`, `ruff format --check` and `pytest` (Python 3.12, with Pango installed for the PDF tests), and frontend `typecheck`, `vitest` and the production build (Node 22)
- [x] Same commands as `scripts/test.sh`, plus the frontend build; pip and npm downloads are cached
- [ ] First run on GitHub pending. Local runs of the same commands pass
- Deployment: Recall is local-first and needs Ollama, so there is no hosted deployment. Options for later: a release workflow that attaches a built frontend to a GitHub Release, or a Docker image
