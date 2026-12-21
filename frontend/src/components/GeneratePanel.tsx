import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import type { Detail, Job, Mode, Note } from "../types/notes";

const ACTIVE = [
  "pending",
  "extracting_information",
  "generating_notes",
  "verifying_evidence",
  "exporting",
];

interface Props {
  videoId: number;
  hasDescriptionLinks?: boolean;
  onNote: (note: Note) => void;
}

export function GeneratePanel({ videoId, onNote }: Props) {
  const [mode, setMode] = useState<Mode>("organized");
  const [detail, setDetail] = useState<Detail>("balanced");
  const [descLinks, setDescLinks] = useState(false);
  const [secondPass, setSecondPass] = useState(false);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);

  const active = job !== null && ACTIVE.includes(job.status);

  const guard = useCallback(async (action: () => Promise<Job>) => {
    setError(null);
    try {
      setJob(await action());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    }
  }, []);

  useEffect(() => {
    if (!job || !ACTIVE.includes(job.status)) return;
    const timer = setInterval(async () => {
      try {
        const latest = await api.getJob(job.id);
        setJob(latest);
        if (latest.status === "completed" && latest.note_id)
          onNote(await api.getNote(latest.note_id));
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Lost contact with the backend.",
        );
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [job, onNote]);

  return (
    <section
      aria-label="Generate notes"
      className="space-y-3 rounded border border-slate-200 p-4"
    >
      <div className="flex flex-wrap items-end gap-4 text-sm">
        <label className="block">
          <span className="block text-xs font-medium text-slate-600">Mode</span>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as Mode)}
            disabled={active}
            className="mt-1 rounded border border-slate-300 px-2 py-2"
          >
            <option value="organized">Organized Study Notes</option>
            <option value="strict">Strict Extraction</option>
          </select>
        </label>
        <label className="block">
          <span className="block text-xs font-medium text-slate-600">
            Detail
          </span>
          <select
            value={detail}
            onChange={(e) => setDetail(e.target.value as Detail)}
            disabled={active}
            className="mt-1 rounded border border-slate-300 px-2 py-2"
          >
            <option value="concise">Concise</option>
            <option value="balanced">Balanced</option>
            <option value="detailed">Detailed</option>
          </select>
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={descLinks}
            onChange={(e) => setDescLinks(e.target.checked)}
            disabled={active}
          />
          Include links from the video description
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={secondPass}
            onChange={(e) => setSecondPass(e.target.checked)}
            disabled={active}
          />
          Second-pass model check (slower)
        </label>
        <button
          type="button"
          disabled={active}
          onClick={() =>
            void guard(() =>
              api.generateNotes(videoId, {
                mode,
                detail,
                include_description_links: descLinks,
                llm_verification: secondPass,
              }),
            )
          }
          className="rounded bg-brand-700 px-4 py-2 font-medium text-white disabled:opacity-50"
        >
          Generate notes
        </button>
      </div>

      {error && (
        <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-800">
          {error}
        </p>
      )}

      {job && (
        <div role="status" className="text-sm text-slate-700">
          {active && (
            <p>
              {job.stage ?? "Waiting in the queue"}
              {job.progress_current !== null &&
                job.progress_total !== null &&
                ` (${job.progress_current} of ${job.progress_total})`}
              {job.cancel_requested && " · stopping after the current step…"}
            </p>
          )}
          {job.status === "completed" && <p>Notes generated.</p>}
          {job.status === "cancelled" && <p>Cancelled.</p>}
          {job.status === "failed" && (
            <p className="text-red-800">Failed: {job.error_message}</p>
          )}
          <div className="mt-2 flex gap-3">
            {active && !job.cancel_requested && (
              <button
                type="button"
                onClick={() => void guard(() => api.cancelJob(job.id))}
                className="text-brand-700 underline"
              >
                Cancel
              </button>
            )}
            {(job.status === "failed" || job.status === "cancelled") && (
              <button
                type="button"
                onClick={() => void guard(() => api.retryJob(job.id))}
                className="text-brand-700 underline"
              >
                Retry (keeps finished steps)
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
