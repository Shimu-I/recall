import { AlertTriangle, ExternalLink, Loader2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../services/api";
import type { Transcript, Video } from "../types/video";
import { formatTime } from "../lib/format";
import { GeneratePanel } from "../components/GeneratePanel";
import { ExportControls } from "../components/ExportControls";
import { NotesView } from "../components/NotesView";
import type { Note, SourceSegment } from "../types/notes";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export function GenerateNotes() {
  const [params] = useSearchParams();
  const [url, setUrl] = useState(params.get("url") ?? "");
  const autoStarted = useRef(false);
  const [video, setVideo] = useState<Video | null>(null);
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [note, setNote] = useState<Note | null>(null);
  const [sources, setSources] = useState<SourceSegment[]>([]);
  const [language, setLanguage] = useState("");
  const [pasted, setPasted] = useState("");
  const [busy, setBusy] = useState<"video" | "transcript" | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run<T>(
    kind: "video" | "transcript",
    action: () => Promise<T>,
  ): Promise<T | null> {
    setBusy(kind);
    setError(null);
    try {
      return await action();
    } catch (err) {
      setError(errorMessage(err));
      return null;
    } finally {
      setBusy(null);
    }
  }

  async function lookUp(link: string) {
    const result = await run("video", () => api.submitVideo(link));
    if (!result) return;
    setVideo(result);
    setTranscript(null);
    setNote(null);
    setLanguage("");
    if (result.has_transcript) {
      const existing = await run("transcript", () =>
        api.getTranscript(result.id),
      );
      if (existing) setTranscript(existing);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void lookUp(url);
  }

  // Arriving from the dashboard with ?url=... starts the lookup right away (once).
  useEffect(() => {
    const initial = params.get("url");
    if (initial && !autoStarted.current) {
      autoStarted.current = true;
      void lookUp(initial);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onFetchTranscript() {
    if (!video) return;
    const result = await run("transcript", () =>
      api.fetchTranscript(video.id, language || null),
    );
    if (result) setTranscript(result);
  }

  async function onUseText() {
    if (!video) return;
    const result = await run("transcript", () =>
      api.uploadTranscript(video.id, pasted),
    );
    if (result) setTranscript(result);
  }

  async function onNote(created: Note) {
    setNote(created);
    try {
      setSources(await api.getNoteSegments(created.id));
    } catch {
      setSources([]);
    }
  }

  async function onVerify() {
    if (!note) return;
    const result = await run("transcript", () => api.verifyNote(note.id));
    if (result) setNote(result);
  }

  async function onFile(file: File | undefined) {
    if (file) setPasted(await file.text());
  }

  const languages = Array.from(
    new Set(video?.captions?.map((c) => c.language) ?? []),
  );

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-brand-700">
          Generate Notes
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Paste a YouTube video URL, review the transcript, then generate notes
          with a local model.
        </p>
      </div>

      <form onSubmit={onSubmit} className="flex gap-2">
        <label htmlFor="url" className="sr-only">
          YouTube URL
        </label>
        <input
          id="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://www.youtube.com/watch?v=..."
          className="flex-1 rounded border border-slate-300 px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={busy !== null || url.trim() === ""}
          className="rounded bg-brand-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {busy === "video" ? "Looking up…" : "Look up video"}
        </button>
      </form>

      {error && (
        <div
          role="alert"
          className="flex gap-2 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-800"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden />
          <span>{error}</span>
        </div>
      )}

      {video && (
        <section
          aria-label="Video"
          className="flex gap-4 rounded border border-slate-200 p-4"
        >
          {video.thumbnail_url && (
            <img
              src={video.thumbnail_url}
              alt=""
              className="h-24 w-40 rounded object-cover"
            />
          )}
          <div className="min-w-0 space-y-1 text-sm">
            <h2 className="text-lg font-semibold text-slate-900">
              {video.title ?? "Untitled video"}
            </h2>
            <p className="text-slate-600">
              {video.channel ?? "Unknown channel"}
              {video.duration_seconds !== null &&
                ` · ${formatTime(video.duration_seconds)}`}
            </p>
            <a
              href={video.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-brand-700 underline"
            >
              {video.url} <ExternalLink className="h-3 w-3" aria-hidden />
            </a>
            <p className="text-slate-600">
              Captions:{" "}
              {video.captions && video.captions.length > 0
                ? video.captions
                    .filter(
                      (c, i, all) =>
                        all.findIndex(
                          (x) =>
                            x.language === c.language && x.source === c.source,
                        ) === i,
                    )
                    .slice(0, 6)
                    .map((c) => `${c.language} (${c.source})`)
                    .join(", ") + (video.captions.length > 6 ? ", …" : "")
                : "none found"}
            </p>
          </div>
        </section>
      )}

      {video && !transcript && (
        <section
          aria-label="Transcript source"
          className="space-y-4 rounded border border-slate-200 p-4"
        >
          <div className="flex flex-wrap items-end gap-3">
            {languages.length > 0 && (
              <div>
                <label
                  htmlFor="lang"
                  className="block text-xs font-medium text-slate-600"
                >
                  Preferred language
                </label>
                <select
                  id="lang"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="mt-1 rounded border border-slate-300 px-2 py-2 text-sm"
                >
                  <option value="">Automatic</option>
                  {languages.map((l) => (
                    <option key={l} value={l}>
                      {l}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <button
              type="button"
              onClick={onFetchTranscript}
              disabled={busy !== null}
              className="rounded bg-brand-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {busy === "transcript" ? "Retrieving…" : "Get YouTube captions"}
            </button>
          </div>
          <div>
            <label
              htmlFor="paste"
              className="block text-xs font-medium text-slate-600"
            >
              Or provide a transcript (plain text, .srt or .vtt)
            </label>
            <textarea
              id="paste"
              value={pasted}
              onChange={(e) => setPasted(e.target.value)}
              rows={5}
              className="mt-1 w-full rounded border border-slate-300 p-2 text-sm"
            />
            <div className="mt-2 flex items-center gap-3">
              <input
                type="file"
                accept=".txt,.srt,.vtt,text/plain"
                aria-label="Transcript file"
                onChange={(e) => void onFile(e.target.files?.[0])}
                className="text-sm"
              />
              <button
                type="button"
                onClick={onUseText}
                disabled={busy !== null || pasted.trim() === ""}
                className="rounded border border-brand-700 px-3 py-1.5 text-sm text-brand-700 disabled:opacity-50"
              >
                Use this transcript
              </button>
            </div>
          </div>
        </section>
      )}

      {busy === "transcript" && (
        <p
          className="flex items-center gap-2 text-sm text-slate-600"
          role="status"
        >
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Working…
        </p>
      )}

      {transcript && video && (
        <GeneratePanel videoId={video.id} onNote={onNote} />
      )}

      {note && <ExportControls noteId={note.id} />}

      {note && (
        <NotesView
          document={note.content}
          segments={sources}
          onVerify={() => void onVerify()}
        />
      )}

      {transcript && video && (
        <section aria-label="Transcript preview" className="space-y-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <span className="rounded bg-brand-100 px-2 py-0.5 font-medium text-brand-700">
              {transcript.provenance}
            </span>
            <span className="text-slate-600">
              {transcript.segment_count} segments
              {transcript.language && ` · ${transcript.language}`}
            </span>
            <button
              type="button"
              onClick={() => setTranscript(null)}
              className="text-brand-700 underline"
            >
              Use a different transcript
            </button>
          </div>
          {transcript.warnings.map((w) => (
            <p
              key={w}
              className="rounded bg-amber-50 p-2 text-sm text-amber-900"
            >
              {w}
            </p>
          ))}
          <ol className="max-h-[28rem] divide-y divide-slate-100 overflow-y-auto rounded border border-slate-200">
            {transcript.segments.map((s) => (
              <li key={s.index} className="flex gap-3 px-3 py-2 text-sm">
                {s.timestamp_url && s.start_seconds !== null ? (
                  <a
                    href={s.timestamp_url}
                    target="_blank"
                    rel="noreferrer"
                    className="w-14 shrink-0 font-mono text-brand-700 underline"
                  >
                    {formatTime(s.start_seconds)}
                  </a>
                ) : (
                  <span className="w-14 shrink-0 text-slate-400">—</span>
                )}
                <span>{s.text}</span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}
