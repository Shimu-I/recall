import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ExportControls } from "../components/ExportControls";
import { NotesView } from "../components/NotesView";
import { formatTime } from "../lib/format";
import { api } from "../services/api";
import type { Block, Note, NotesDocument, SourceSegment } from "../types/notes";

const TEXT_TYPES = ["paragraph", "highlight", "warning", "example", "code", "definition"];
const LIST_TYPES = ["bullets", "steps"];

function BlockEditor({ block, onChange, onDelete }: { block: Block; onChange: (b: Block) => void; onDelete: () => void }) {
  return (
    <div className="space-y-1 rounded border border-slate-200 p-2">
      <div className="flex items-center justify-between text-xs text-slate-500">
        <span>
          {block.type}
          {block.verification_status === "needs_review" && " · needs review"}
        </span>
        <button type="button" onClick={onDelete} className="text-red-700 underline">
          Delete block
        </button>
      </div>
      {block.type === "definition" && (
        <input
          aria-label="Term"
          value={block.term ?? ""}
          onChange={(e) => onChange({ ...block, term: e.target.value })}
          className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
        />
      )}
      {TEXT_TYPES.includes(block.type) && (
        <textarea
          aria-label={`${block.type} text`}
          value={block.text ?? ""}
          onChange={(e) => onChange({ ...block, text: e.target.value })}
          rows={3}
          className="w-full rounded border border-slate-300 p-2 text-sm"
        />
      )}
      {LIST_TYPES.includes(block.type) && (
        <textarea
          aria-label={`${block.type} items, one per line`}
          value={block.items.join("\n")}
          onChange={(e) => onChange({ ...block, items: e.target.value.split("\n") })}
          rows={Math.max(3, block.items.length)}
          className="w-full rounded border border-slate-300 p-2 text-sm"
        />
      )}
      {block.type === "table" && (
        <div className="overflow-x-auto">
          <table className="text-sm">
            <thead>
              <tr>
                {block.headers.map((h, c) => (
                  <th key={c}>
                    <input
                      aria-label={`Header ${c + 1}`}
                      value={h}
                      onChange={(e) => onChange({ ...block, headers: block.headers.map((x, i) => (i === c ? e.target.value : x)) })}
                      className="w-32 rounded border border-slate-300 px-1 py-0.5 font-semibold"
                    />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, r) => (
                <tr key={r}>
                  {row.map((cell, c) => (
                    <td key={c}>
                      <input
                        aria-label={`Row ${r + 1} column ${c + 1}`}
                        value={cell}
                        onChange={(e) =>
                          onChange({
                            ...block,
                            rows: block.rows.map((rw, i) => (i === r ? rw.map((x, j) => (j === c ? e.target.value : x)) : rw)),
                          })
                        }
                        className="w-32 rounded border border-slate-300 px-1 py-0.5"
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function NoteEditor() {
  const { noteId } = useParams();
  const id = Number(noteId);
  const [note, setNote] = useState<Note | null>(null);
  const [doc, setDoc] = useState<NotesDocument | null>(null);
  const [segments, setSegments] = useState<SourceSegment[]>([]);
  const [editing, setEditing] = useState(false);
  const [showTranscript, setShowTranscript] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getNote(id)
      .then(async (n) => {
        if (cancelled) return;
        setNote(n);
        setDoc(n.content);
        setSegments(await api.getNoteSegments(id).catch(() => []));
      })
      .catch((err: unknown) => !cancelled && setError(err instanceof Error ? err.message : "Could not load the notes."));
    return () => {
      cancelled = true;
    };
  }, [id]);

  const update = (next: NotesDocument) => {
    setDoc(next);
    setDirty(true);
    setMessage(null);
  };

  async function save() {
    if (!doc) return;
    setBusy(true);
    setError(null);
    try {
      await api.updateNote(id, doc);
      const checked = await api.verifyNote(id);
      setNote(checked);
      setDoc(checked.content);
      setDirty(false);
      setMessage("Saved and re-checked against the transcript.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  async function recheck() {
    setBusy(true);
    try {
      const checked = await api.verifyNote(id);
      setNote(checked);
      setDoc(checked.content);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not re-check.");
    } finally {
      setBusy(false);
    }
  }

  const nav = useMemo(() => doc?.sections.map((s, i) => ({ heading: s.heading, i })) ?? [], [doc]);

  if (error && !doc) {
    return (
      <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
        {error} <Link to="/library" className="underline">Back to library</Link>
      </p>
    );
  }
  if (!doc || !note) return <p className="text-sm text-slate-600">Loading…</p>;

  return (
    <div className="flex gap-6">
      <nav aria-label="Note sections" className="sticky top-4 hidden h-fit w-52 shrink-0 text-sm lg:block">
        <Link to="/library" className="text-xs text-brand-700 underline">
          ← Library
        </Link>
        <p className="mt-3 text-xs font-semibold uppercase text-slate-500">Sections</p>
        <ul className="mt-1 space-y-1">
          {nav.map(({ heading, i }) => (
            <li key={i}>
              <a href={`#section-${i}`} className="text-slate-700 hover:underline">
                {heading}
              </a>
              {doc.sections[i]?.start_seconds != null && (
                <span className="ml-1 font-mono text-xs text-slate-400">{formatTime(doc.sections[i]!.start_seconds!)}</span>
              )}
            </li>
          ))}
        </ul>
        {doc.resources.length > 0 && (
          <>
            <p className="mt-4 text-xs font-semibold uppercase text-slate-500">Resources ({doc.resources.length})</p>
            <ul className="mt-1 space-y-1">
              {doc.resources.map((r) => (
                <li key={r.url} className="truncate text-xs">
                  <a href={r.url.startsWith("http") ? r.url : `https://${r.url}`} target="_blank" rel="noreferrer" className="text-brand-700 underline">
                    {r.url}
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}
      </nav>

      <div className="min-w-0 flex-1 space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setEditing((e) => !e)}
            className="rounded border border-brand-700 px-3 py-1.5 text-sm text-brand-700"
          >
            {editing ? "Done editing" : "Edit notes"}
          </button>
          <button
            type="button"
            onClick={() => setShowTranscript((s) => !s)}
            className="rounded border border-slate-300 px-3 py-1.5 text-sm"
            aria-pressed={showTranscript}
          >
            {showTranscript ? "Hide transcript" : "Compare with transcript"}
          </button>
          {dirty && (
            <button
              type="button"
              onClick={() => void save()}
              disabled={busy}
              className="rounded bg-brand-700 px-4 py-1.5 text-sm font-medium text-white disabled:opacity-50"
            >
              {busy ? "Saving…" : "Save changes"}
            </button>
          )}
          {dirty && <span className="text-xs text-amber-800">Unsaved changes</span>}
          {message && <span className="text-xs text-slate-600">{message}</span>}
        </div>
        {error && (
          <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
            {error}
          </p>
        )}
        <ExportControls noteId={id} />
        {dirty && <p className="text-xs text-slate-500">Exports use the last saved version.</p>}

        {editing ? (
          <div className="space-y-6">
            {doc.sections.map((section, si) => (
              <section key={si} id={`section-${si}`} className="space-y-2 border-t border-slate-200 pt-3">
                <input
                  aria-label={`Heading of section ${si + 1}`}
                  value={section.heading}
                  onChange={(e) =>
                    update({ ...doc, sections: doc.sections.map((s, i) => (i === si ? { ...s, heading: e.target.value } : s)) })
                  }
                  className="w-full rounded border border-slate-300 px-2 py-1.5 text-lg font-semibold text-brand-700"
                />
                {section.blocks.map((block, bi) => (
                  <BlockEditor
                    key={bi}
                    block={block}
                    onChange={(b) =>
                      update({
                        ...doc,
                        sections: doc.sections.map((s, i) =>
                          i === si ? { ...s, blocks: s.blocks.map((x, j) => (j === bi ? b : x)) } : s,
                        ),
                      })
                    }
                    onDelete={() =>
                      update({
                        ...doc,
                        sections: doc.sections.map((s, i) => (i === si ? { ...s, blocks: s.blocks.filter((_, j) => j !== bi) } : s)),
                      })
                    }
                  />
                ))}
              </section>
            ))}
          </div>
        ) : (
          <NotesView document={doc} segments={segments} onVerify={() => void recheck()} />
        )}
      </div>

      {showTranscript && (
        <aside aria-label="Original transcript" className="sticky top-4 h-[85vh] w-80 shrink-0 overflow-y-auto rounded border border-slate-200 p-3 text-xs">
          <p className="mb-2 font-semibold text-slate-700">Original transcript</p>
          <ol className="space-y-2">
            {segments.map((s) => (
              <li key={s.index} id={`seg-${s.index}`}>
                {s.timestamp_url && s.start_seconds !== null ? (
                  <a href={s.timestamp_url} target="_blank" rel="noreferrer" className="mr-2 font-mono text-brand-700 underline">
                    {formatTime(s.start_seconds)}
                  </a>
                ) : null}
                {s.text}
              </li>
            ))}
          </ol>
        </aside>
      )}
    </div>
  );
}
