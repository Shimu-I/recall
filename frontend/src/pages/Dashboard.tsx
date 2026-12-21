import {
  ArrowRight,
  Bookmark,
  Check,
  ChevronDown,
  Clock,
  FileText,
  Link as LinkIcon,
  Loader2,
  Play,
  TriangleAlert,
  Monitor,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { RowMenu } from "../components/RowMenu";
import { Thumb } from "../components/Thumb";
import { BackendStatus } from "../features/system/BackendStatus";
import { useAsync } from "../hooks/useAsync";
import { ACTIVE_STATUSES, statusLabel } from "../lib/status";
import { api } from "../services/api";
import type { CurrentJob } from "../types/app";

const YOUTUBE_HINT = /(youtube\.com|youtu\.be)/i;

function LinkForm({ compact = false }: { compact?: boolean }) {
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const [problem, setProblem] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const value = url.trim();
    if (!YOUTUBE_HINT.test(value)) {
      setProblem("That doesn’t look like a YouTube link.");
      return;
    }
    navigate(`/generate?url=${encodeURIComponent(value)}`);
  }

  return (
    <form onSubmit={submit} className={compact ? "w-full max-w-md" : "w-full max-w-2xl"}>
      <div className="flex overflow-hidden rounded-xl border border-brand-200 bg-white shadow-[0_1px_2px_rgba(77,44,168,0.06)] focus-within:ring-2 focus-within:ring-brand-500">
        <label htmlFor={compact ? "link-compact" : "link"} className="sr-only">
          YouTube link
        </label>
        <LinkIcon className="ml-4 h-4 w-4 self-center text-slate-500" aria-hidden />
        <input
          id={compact ? "link-compact" : "link"}
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            setProblem(null);
          }}
          placeholder="Paste a YouTube link…"
          aria-invalid={problem ? true : undefined}
          className="min-w-0 flex-1 bg-transparent px-3 py-3.5 text-sm outline-none placeholder:text-slate-400"
        />
        <button
          type="submit"
          className="flex items-center gap-2 bg-brand-700 px-5 text-sm font-medium text-white transition-colors hover:bg-brand-800"
        >
          Start <ArrowRight className="h-4 w-4" aria-hidden />
        </button>
      </div>
      {problem && (
        <p role="alert" className="mt-2 text-left text-sm text-red-700">
          {problem}
        </p>
      )}
    </form>
  );
}

function Stat({ icon: Icon, value, label }: { icon: typeof Play; value: number; label: string }) {
  return (
    <div className="px-2 py-4 text-center">
      <p className="flex items-center justify-center gap-2 text-2xl font-semibold text-ink">
        <Icon className="h-5 w-5 text-slate-500" aria-hidden /> {value}
      </p>
      <p className="mt-0.5 text-sm text-slate-600">{label}</p>
    </div>
  );
}

function VerificationPill({ status }: { status: string }) {
  const base = "inline-flex items-center justify-center gap-1.5 rounded-full p-1.5 text-xs sm:w-36 sm:px-3 sm:py-1";
  if (status === "verified")
    return (
      <span className={`${base} bg-brand-100 text-brand-800`} title="Checks passed">
        <Check className="h-3.5 w-3.5" aria-hidden /> <span className="hidden sm:inline">Checks passed</span>
      </span>
    );
  if (status === "needs_review")
    return (
      <span className={`${base} bg-amber-100 text-amber-900`} title="Needs review">
        <TriangleAlert className="h-3.5 w-3.5" aria-hidden /> <span className="hidden sm:inline">Needs review</span>
      </span>
    );
  return (
    <span className={`${base} bg-slate-100 text-slate-600`} title="Not verified">
      <span className="hidden sm:inline">Not verified</span>
      <span className="sm:hidden" aria-hidden>
        ·
      </span>
    </span>
  );
}

function CurrentJobCard({ job, onChange }: { job: CurrentJob; onChange: () => void }) {
  const active = ACTIVE_STATUSES.includes(job.status);
  const measurable = job.progress_current !== null && job.progress_total !== null && job.progress_total > 0;
  const percent = measurable ? Math.round(((job.progress_current ?? 0) / (job.progress_total ?? 1)) * 100) : 0;

  async function act(action: () => Promise<unknown>) {
    try {
      await action();
    } finally {
      onChange();
    }
  }

  if (!active) {
    return (
      <div role="alert" className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm">
        <TriangleAlert className="h-5 w-5 shrink-0 text-amber-600" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="font-medium text-amber-950">Failed to process {job.video_title ? `“${job.video_title}”` : "the video"}.</p>
          {job.error_message && <p className="text-xs text-amber-900">{job.error_message}</p>}
        </div>
        <button
          type="button"
          onClick={() => void act(() => api.retryJob(job.id))}
          className="rounded-lg bg-white px-4 py-1.5 font-medium text-amber-800 ring-1 ring-amber-300 hover:bg-amber-100"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <section aria-label="Processing" className="space-y-3 rounded-xl border border-brand-100 bg-white p-4">
      <div className="flex items-center gap-3">
        <Thumb url={job.thumbnail_url} className="h-12 w-20" />
        <div className="min-w-0">
          <p className="truncate font-medium">{job.video_title ?? "Video"}</p>
          <p className="truncate text-sm text-slate-600">{job.channel ?? ""}</p>
        </div>
      </div>
      <div className="flex items-center justify-between text-sm">
        <p>
          {job.stage ?? statusLabel(job.status)}
          {measurable && ` ${job.progress_current} of ${job.progress_total}`}
        </p>
        <button type="button" onClick={() => void act(() => api.cancelJob(job.id))} className="text-brand-700 hover:underline">
          Cancel
        </button>
      </div>
      <div
        role="progressbar"
        aria-label="Progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={measurable ? percent : undefined}
        className="relative h-1.5 overflow-hidden rounded-full bg-slate-200"
      >
        {measurable ? (
          <div className="h-full rounded-full bg-brand-600 transition-[width] duration-500" style={{ width: `${percent}%` }} />
        ) : (
          <div className="recall-indeterminate absolute h-full w-1/4 rounded-full bg-brand-600" style={{ animation: "recall-indeterminate 1.6s ease-in-out infinite" }} />
        )}
      </div>
      <p className="flex items-center justify-center gap-2 text-sm text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> This may take a few minutes…
      </p>
    </section>
  );
}

function SystemRow() {
  const [open, setOpen] = useState(false);
  const info = useAsync((signal) => api.getSettings(signal));
  const d = info.data;
  const summary = info.error
    ? "Backend not reachable"
    : !d
      ? "Checking…"
      : d.ollama_reachable
        ? `Ollama ready · Model: ${d.ollama_model}${d.model_installed ? "" : " (not installed)"}`
        : "Ollama not reachable";
  return (
    <section aria-label="System status" className="rounded-xl bg-slate-50">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-3 px-4 py-3 text-left text-sm"
      >
        <Monitor className="h-4 w-4 text-slate-600" aria-hidden />
        <span className="flex-1 text-slate-700">
          <span className="font-medium">System Status:</span> {summary}
        </span>
        <ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>
      {open && (
        <div className="px-4 pb-4">
          <BackendStatus />
        </div>
      )}
    </section>
  );
}

export function Dashboard() {
  const stats = useAsync((signal) => api.dashboard(signal));
  const data = stats.data;
  const reload = stats.reload;
  const running = !!data?.current_job && ACTIVE_STATUSES.includes(data.current_job.status);

  useEffect(() => {
    if (!running) return;
    const timer = setInterval(reload, 2000);
    return () => clearInterval(timer);
  }, [running, reload]);

  if (stats.error && !data) {
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-800">
          {stats.error}
        </p>
        <SystemRow />
      </div>
    );
  }
  if (!data) return <p className="text-center text-sm text-slate-500">Loading…</p>;

  const empty = data.total_notes === 0 && !data.current_job;

  return (
    <div className="mx-auto flex max-w-3xl flex-col items-center gap-8 text-center">
      {empty ? (
        <div className="flex flex-col items-center gap-3 pt-16">
          <span className="flex h-20 w-20 items-center justify-center rounded-full bg-brand-100 text-brand-600">
            <Play className="h-9 w-9" aria-hidden />
          </span>
          <h1 className="text-2xl font-semibold">No notes yet</h1>
          <p className="text-sm text-slate-600">Paste a YouTube link to get started.</p>
          <div className="mt-2 flex w-full justify-center">
            <LinkForm compact />
          </div>
        </div>
      ) : (
        <>
          <div className="space-y-3 pt-4">
            <h1 className="text-4xl font-bold tracking-tight md:text-5xl">
              Paste a video. <span className="block text-brand-600 sm:inline">Keep the notes.</span>
            </h1>
            <p className="text-lg text-slate-600">Turn YouTube videos into organized study notes.</p>
          </div>
          <LinkForm />
        </>
      )}

      {data.current_job && (
        <div className="w-full text-left">
          <CurrentJobCard job={data.current_job} onChange={reload} />
        </div>
      )}

      {!empty && (
        <>
          <section aria-label="Totals" className="grid w-full grid-cols-2 divide-slate-200 rounded-2xl bg-slate-50 sm:grid-cols-4 sm:divide-x">
            <Stat icon={Play} value={data.total_videos} label="Videos processed" />
            <Stat icon={FileText} value={data.total_notes} label="Notes generated" />
            <Stat icon={Bookmark} value={data.total_resources} label="Saved resources" />
            <Stat icon={Clock} value={data.active_jobs} label="Jobs running" />
          </section>

          <section aria-label="Recent notes" className="w-full text-left">
            <div className="mb-2 flex items-baseline justify-between">
              <h2 className="text-lg font-semibold">Recent Notes</h2>
              <Link to="/library" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
                View all <ArrowRight className="h-3.5 w-3.5" aria-hidden />
              </Link>
            </div>
            <ul className="divide-y divide-slate-200 border-y border-slate-200">
              {data.recent_notes.map((n) => (
                <li key={n.id} className="flex items-center gap-4 py-3">
                  <Thumb url={n.thumbnail_url} className="h-11 w-16 sm:h-12 sm:w-20" />
                  <div className="min-w-0 flex-1">
                    <Link to={`/library/${n.id}`} className="line-clamp-2 font-medium hover:text-brand-700 hover:underline sm:line-clamp-1">
                      {n.video_title ?? "Untitled video"}
                    </Link>
                    <p className="truncate text-sm text-slate-600">{n.channel ?? "Unknown channel"}</p>
                  </div>
                  <span className="hidden w-28 text-right text-sm text-slate-600 sm:block">
                    {new Date(n.created_at).toLocaleDateString(undefined, { dateStyle: "medium" })}
                  </span>
                  <VerificationPill status={n.verification_status} />
                  <RowMenu noteId={n.id} title={n.video_title ?? "notes"} />
                </li>
              ))}
            </ul>
          </section>
        </>
      )}

      <div className="w-full text-left">
        <SystemRow />
      </div>
    </div>
  );
}
