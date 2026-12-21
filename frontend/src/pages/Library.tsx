import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAsync } from "../hooks/useAsync";
import { formatDate, verificationText } from "../lib/status";
import { api } from "../services/api";
import type { NoteSummary } from "../types/app";
import type { Detail, Mode } from "../types/notes";

type Sort = "newest" | "oldest" | "title";

export function Library() {
  const notes = useAsync((signal) => api.listNotes(signal));
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState("all");
  const [sort, setSort] = useState<Sort>("newest");
  const [message, setMessage] = useState<string | null>(null);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = (notes.data ?? []).filter(
      (n) =>
        (mode === "all" || n.generation_mode === mode) &&
        (q === "" || `${n.video_title ?? ""} ${n.channel ?? ""}`.toLowerCase().includes(q)),
    );
    return [...list].sort((a, b) =>
      sort === "title"
        ? (a.video_title ?? "").localeCompare(b.video_title ?? "")
        : sort === "oldest"
          ? a.created_at.localeCompare(b.created_at)
          : b.created_at.localeCompare(a.created_at),
    );
  }, [notes.data, query, mode, sort]);

  async function reprocess(note: NoteSummary) {
    setMessage(null);
    try {
      await api.generateNotes(note.video_id, {
        mode: note.generation_mode as Mode,
        detail: note.detail_level as Detail,
        include_description_links: false,
        llm_verification: false,
      });
      navigate("/queue");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not start reprocessing.");
    }
  }

  async function remove(note: NoteSummary) {
    if (!window.confirm(`Delete these notes for "${note.video_title ?? "this video"}"? The transcript is kept.`)) return;
    await api.deleteNote(note.id);
    notes.reload();
  }

  return (
    <div className="max-w-4xl space-y-4">
      <h1 className="text-2xl font-semibold text-brand-700">My Library</h1>
      <div className="flex flex-wrap gap-3 text-sm">
        <label className="sr-only" htmlFor="q">
          Search library
        </label>
        <input
          id="q"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search title or channel"
          className="flex-1 rounded border border-slate-300 px-3 py-2"
        />
        <label className="sr-only" htmlFor="mode">
          Filter by mode
        </label>
        <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)} className="rounded border border-slate-300 px-2 py-2">
          <option value="all">All modes</option>
          <option value="organized">Organized Study Notes</option>
          <option value="strict">Strict Extraction</option>
        </select>
        <label className="sr-only" htmlFor="sort">
          Sort
        </label>
        <select id="sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="rounded border border-slate-300 px-2 py-2">
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="title">Title A–Z</option>
        </select>
      </div>

      {notes.error && (
        <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
          {notes.error}
        </p>
      )}
      {message && (
        <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
          {message}
        </p>
      )}
      {notes.data && notes.data.length === 0 && (
        <p className="text-sm text-slate-600">
          Nothing saved yet. <Link to="/generate" className="text-brand-700 underline">Generate your first notes</Link>.
        </p>
      )}
      {notes.data && notes.data.length > 0 && visible.length === 0 && (
        <p className="text-sm text-slate-600">No notes match your search.</p>
      )}

      <ul className="space-y-3">
        {visible.map((n) => (
          <li key={n.id} className="flex gap-4 rounded border border-slate-200 p-3">
            {n.thumbnail_url && <img src={n.thumbnail_url} alt="" className="h-20 w-36 shrink-0 rounded object-cover" />}
            <div className="min-w-0 flex-1 space-y-1 text-sm">
              <Link to={`/library/${n.id}`} className="block truncate text-base font-semibold text-brand-700 underline">
                {n.video_title ?? "Untitled video"}
              </Link>
              <p className="text-slate-600">
                {n.channel ?? "Unknown channel"} · {formatDate(n.created_at)}
              </p>
              <p className="text-xs text-slate-500">
                {n.generation_mode === "strict" ? "Strict Extraction" : "Organized Study Notes"} · {n.detail_level}
                {n.transcript_language && ` · transcript ${n.transcript_language}`} · {verificationText(n.verification_status)}
                {" · exported: "}
                {n.exports.length > 0 ? n.exports.join(", ") : "none yet"}
              </p>
              <div className="flex flex-wrap gap-4 pt-1 text-xs">
                <Link to={`/library/${n.id}`} className="text-brand-700 underline">
                  Open
                </Link>
                {(["md", "docx", "pdf"] as const).map((f) => (
                  <a key={f} href={`/api/notes/${n.id}/export?format=${f}`} download className="text-brand-700 underline">
                    Download {f.toUpperCase()}
                  </a>
                ))}
                <button type="button" onClick={() => void reprocess(n)} className="text-brand-700 underline">
                  Reprocess
                </button>
                <button type="button" onClick={() => void remove(n)} className="text-red-700 underline">
                  Delete
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
