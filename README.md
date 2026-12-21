# Recall

[![CI](https://github.com/Shimu-I/recall/actions/workflows/ci.yml/badge.svg)](https://github.com/Shimu-I/recall/actions/workflows/ci.yml)

Local-first tool that turns YouTube videos into source-faithful study notes.

> *Preserve what the speaker teaches. Improve how the information is organized. Never invent what the speaker did not say.*

**Status: early development.** The pipeline from URL to exported notes is implemented and covered by automated tests, but it has not yet been run against live YouTube or a real Ollama model, and no output quality has been measured. No benchmark results exist yet.

## Currently implemented
- Paste a YouTube URL, see its details, and retrieve captions with yt-dlp (manual first, then auto-generated), or paste/upload a transcript (`.srt`, `.vtt`, text)
- Generate structured notes with a local Ollama model: Strict Extraction or Organized Study Notes, three detail levels, runs as a background job (progress, cancel, retry, resumes after a restart)
- Every note block cites transcript segments; automatic evidence checks flag unsupported numbers, terms, wording and links for review, with a "Show source" view and clickable video timestamps
- Export to Markdown, DOCX and PDF, all rendered from the same stored notes
- Dashboard shows real backend/database status and whether FFmpeg, yt-dlp, faster-whisper and Ollama are available

- Dashboard with real statistics, searchable library, processing queue, settings page and a notes editor with a side-by-side transcript panel

## Not built yet
Whisper speech-to-text fallback, evaluation benchmark, screenshots. See `docs/development.md`.

## Long-term possibilities
See `docs/roadmap.md`. Nothing there is implemented.

## Quick start (Ubuntu)
Requires Python 3.12+, Node.js 22+, FFmpeg, and Pango for PDF export, plus Ollama with a model you install yourself.
```bash
sudo apt install ffmpeg libpango-1.0-0 libpangoft2-1.0-0
ollama pull qwen2.5:3b-instruct   # default model; set RECALL_OLLAMA_MODEL to use another
./scripts/setup.sh   # venv + dependencies
./scripts/dev.sh     # backend :8000, frontend :5173
./scripts/test.sh    # lint + all tests
```
Open http://localhost:5173. API docs: http://127.0.0.1:8000/docs.
