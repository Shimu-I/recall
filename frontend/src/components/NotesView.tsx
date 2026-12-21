import { AlertTriangle } from "lucide-react";
import { useState } from "react";
import { formatTime } from "../lib/format";
import type { Block, NotesDocument, SourceSegment } from "../types/notes";

function Timestamp({
  videoUrl,
  seconds,
}: {
  videoUrl: string;
  seconds: number | null;
}) {
  if (seconds === null) return null;
  return (
    <a
      href={`${videoUrl}&t=${Math.floor(seconds)}s`}
      target="_blank"
      rel="noreferrer"
      className="font-mono text-xs text-brand-700 underline"
    >
      {formatTime(seconds)}
    </a>
  );
}

function BlockView({ block, segments }: { block: Block; segments: Map<number, SourceSegment> }) {
  const [showSource, setShowSource] = useState(false);
  const flag = block.verification_status === "needs_review" || block.uncertain;
  const body = (() => {
    switch (block.type) {
      case "bullets":
        return (
          <ul className="list-disc space-y-1 pl-5">
            {block.items.map((i, n) => (
              <li key={n}>{i}</li>
            ))}
          </ul>
        );
      case "steps":
        return (
          <ol className="list-decimal space-y-1 pl-5">
            {block.items.map((i, n) => (
              <li key={n}>{i}</li>
            ))}
          </ol>
        );
      case "definition":
        return (
          <p className="rounded bg-brand-50 px-3 py-2">
            <strong>{block.term}</strong>: {block.text}
          </p>
        );
      case "highlight":
        return (
          <p className="rounded border-l-4 border-brand-500 bg-brand-50 px-3 py-2">
            {block.emphasis === "explicit" && (
              <span className="mr-2 text-xs font-semibold uppercase text-brand-700">
                Speaker stressed
              </span>
            )}
            {block.text}
          </p>
        );
      case "warning":
        return (
          <p className="rounded border-l-4 border-amber-500 bg-amber-50 px-3 py-2">
            {block.text}
          </p>
        );
      case "code":
        return (
          <pre className="overflow-x-auto rounded bg-slate-100 p-3 text-xs">
            {block.text}
          </pre>
        );
      case "table":
        return (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr>
                  {block.headers.map((h, n) => (
                    <th
                      key={n}
                      className="border border-slate-300 bg-brand-50 px-2 py-1 text-left"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {block.rows.map((row, r) => (
                  <tr key={r}>
                    {row.map((cell, c) => (
                      <td key={c} className="border border-slate-300 px-2 py-1">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      default:
        return <p>{block.text}</p>;
    }
  })();
  return (
    <div className="space-y-1">
      {body}
      <button
        type="button"
        onClick={() => setShowSource((v) => !v)}
        aria-expanded={showSource}
        className="text-xs text-slate-500 underline"
      >
        {showSource ? "Hide source" : "Show source"}
      </button>
      {showSource && (
        <ul className="rounded bg-slate-50 p-2 text-xs text-slate-700">
          {block.source_segments.map((id) => {
            const seg = segments.get(id);
            return (
              <li key={id} className="py-0.5">
                {seg ? (
                  <>
                    {seg.timestamp_url && seg.start_seconds !== null && (
                      <a href={seg.timestamp_url} target="_blank" rel="noreferrer" className="mr-2 font-mono text-brand-700 underline">
                        {formatTime(seg.start_seconds)}
                      </a>
                    )}
                    {seg.text}
                  </>
                ) : (
                  <span>Segment {id} (transcript not loaded)</span>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {flag && (
        <p className="flex items-center gap-1 text-xs text-amber-800">
          <AlertTriangle className="h-3 w-3" aria-hidden />
          {block.verification_notes.length > 0
            ? block.verification_notes.join(" ")
            : "Marked uncertain. Check against the transcript."}
        </p>
      )}
    </div>
  );
}

export function NotesView({
  document: doc,
  segments = [],
  onVerify,
}: {
  document: NotesDocument;
  segments?: SourceSegment[];
  onVerify?: () => void;
}) {
  const url = doc.metadata.video_url;
  const byId = new Map(segments.map((s) => [s.index, s]));
  const v = doc.verification;
  return (
    <article aria-label="Generated notes" className="space-y-6">
      <header>
        <h2 className="text-xl font-semibold text-brand-700">
          {doc.metadata.video_title ?? "Notes"}
        </h2>
        <p className="text-xs text-slate-500">
          {doc.metadata.mode === "strict"
            ? "Strict Extraction"
            : "Organized Study Notes"}{" "}
          · {doc.metadata.detail} · model {doc.metadata.model} · prompt{" "}
          {doc.metadata.prompt_version} ·{" "}
          {doc.verification_status === "not_verified"
            ? "not verified"
            : doc.verification_status === "verified"
              ? "automatic checks passed"
              : "needs review"}
        </p>
        {v && (
          <p className="mt-1 text-xs text-slate-600">
            {v.supported} of {v.blocks} blocks passed the automatic evidence check; {v.needs_review} flagged
            {v.resources_unverified > 0 && `; ${v.resources_unverified} link(s) not confirmed`}.
            These checks catch unsupported wording, numbers, terms and links, but are not proof: use
            “Show source” to confirm anything important.
            {onVerify && (
              <button type="button" onClick={onVerify} className="ml-2 text-brand-700 underline">
                Re-check
              </button>
            )}
          </p>
        )}
      </header>
      {doc.warnings.map((w) => (
        <p key={w} className="rounded bg-amber-50 p-2 text-sm text-amber-900">
          {w}
        </p>
      ))}
      {doc.sections.map((section, i) => (
        <section key={i} className="space-y-3 border-t border-slate-200 pt-4">
          <h3 className="flex items-baseline gap-3 text-lg font-semibold text-brand-700">
            {section.heading}
            <Timestamp videoUrl={url} seconds={section.start_seconds} />
          </h3>
          {section.blocks.map((b, n) => (
            <BlockView key={n} block={b} segments={byId} />
          ))}
        </section>
      ))}
      {doc.key_takeaways.length > 0 && (
        <section className="border-t border-slate-200 pt-4">
          <h3 className="text-lg font-semibold text-brand-700">
            Key takeaways
          </h3>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {doc.key_takeaways.map((t, i) => (
              <li key={i}>{t.text}</li>
            ))}
          </ul>
        </section>
      )}
      {doc.resources.length > 0 && (
        <section className="border-t border-slate-200 pt-4">
          <h3 className="text-lg font-semibold text-brand-700">
            Resources and references
          </h3>
          <table className="mt-2 w-full border-collapse text-sm">
            <thead>
              <tr className="bg-brand-50 text-left">
                <th className="border border-slate-300 px-2 py-1">
                  What the speaker said
                </th>
                <th className="border border-slate-300 px-2 py-1">Link</th>
                <th className="border border-slate-300 px-2 py-1">Source</th>
              </tr>
            </thead>
            <tbody>
              {doc.resources.map((r) => (
                <tr key={r.url}>
                  <td className="border border-slate-300 px-2 py-1">
                    {r.context ?? "Description not provided in the transcript."}
                  </td>
                  <td className="border border-slate-300 px-2 py-1 break-all">
                    <a
                      href={
                        r.url.startsWith("http") ? r.url : `https://${r.url}`
                      }
                      target="_blank"
                      rel="noreferrer"
                      className="text-brand-700 underline"
                    >
                      {r.url}
                    </a>
                  </td>
                  <td className="border border-slate-300 px-2 py-1">
                    {r.source === "transcript"
                      ? "Transcript"
                      : "Video description"}
                    {r.timestamp_seconds !== null && (
                      <>
                        {" "}
                        <Timestamp
                          videoUrl={url}
                          seconds={r.timestamp_seconds}
                        />
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </article>
  );
}
