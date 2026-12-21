import { useEffect } from "react";
import { Link } from "react-router-dom";
import { useAsync } from "../hooks/useAsync";
import { ACTIVE_STATUSES, formatDate, statusLabel } from "../lib/status";
import { api } from "../services/api";

export function Queue() {
  const jobs = useAsync((signal) => api.listJobs(signal));
  const reload = jobs.reload;
  const anyActive = jobs.data?.some((j) => ACTIVE_STATUSES.includes(j.status)) ?? false;

  useEffect(() => {
    if (!anyActive) return;
    const timer = setInterval(reload, 2000);
    return () => clearInterval(timer);
  }, [anyActive, reload]);

  async function act(action: () => Promise<unknown>) {
    try {
      await action();
    } finally {
      reload();
    }
  }

  return (
    <div className="max-w-4xl space-y-4">
      <h1 className="text-2xl font-semibold text-brand-700">Processing Queue</h1>
      <p className="text-sm text-slate-600">
        Jobs run one at a time to keep CPU and memory use predictable. Unfinished jobs resume after a restart.
      </p>
      {jobs.error && (
        <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
          {jobs.error}
        </p>
      )}
      {jobs.data && jobs.data.length === 0 && <p className="text-sm text-slate-600">No jobs yet.</p>}
      <ul className="space-y-3">
        {jobs.data?.map((j) => {
          const active = ACTIVE_STATUSES.includes(j.status);
          return (
            <li key={j.id} className="rounded border border-slate-200 p-3 text-sm">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="font-medium">
                  Job {j.id} · {j.params.mode === "strict" ? "Strict Extraction" : "Organized Study Notes"}, {j.params.detail}
                </p>
                <p className="text-xs text-slate-500">{formatDate(j.updated_at)}</p>
              </div>
              <p className="mt-1 text-slate-700">
                {statusLabel(j.status)}
                {active && j.stage && ` · ${j.stage}`}
                {active && j.progress_current !== null && j.progress_total !== null && ` (${j.progress_current} of ${j.progress_total})`}
                {j.cancel_requested && active && " · stopping after the current step"}
              </p>
              {j.status === "failed" && j.error_message && <p className="mt-1 text-red-800">{j.error_message}</p>}
              <div className="mt-2 flex gap-4 text-xs">
                {active && !j.cancel_requested && (
                  <button type="button" onClick={() => void act(() => api.cancelJob(j.id))} className="text-brand-700 underline">
                    Cancel
                  </button>
                )}
                {(j.status === "failed" || j.status === "cancelled") && (
                  <button type="button" onClick={() => void act(() => api.retryJob(j.id))} className="text-brand-700 underline">
                    Retry (keeps finished steps)
                  </button>
                )}
                {j.status === "completed" && j.note_id && (
                  <Link to={`/library/${j.note_id}`} className="text-brand-700 underline">
                    Open notes
                  </Link>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
