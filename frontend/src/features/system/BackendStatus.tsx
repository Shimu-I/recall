import { CheckCircle2, CircleAlert, CircleDashed, RefreshCw } from "lucide-react";
import { useAsync } from "../../hooks/useAsync";
import { api } from "../../services/api";
import type { CheckResult } from "../../types/system";

const TOOL_LABELS: Record<string, string> = {
  ffmpeg: "FFmpeg",
  yt_dlp: "yt-dlp",
  faster_whisper: "faster-whisper",
  ollama: "Ollama",
};

function Row({ label, result, optional }: { label: string; result: CheckResult; optional?: boolean }) {
  const Icon = result.ok ? CheckCircle2 : optional ? CircleDashed : CircleAlert;
  const color = result.ok ? "text-emerald-600" : optional ? "text-slate-400" : "text-red-600";
  return (
    <li className="flex items-start gap-3 py-2">
      <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${color}`} aria-hidden />
      <div>
        <p className="text-sm font-medium">
          {label}{" "}
          <span className="font-normal text-slate-500">
            {result.ok ? "available" : optional ? "not available (optional for now)" : "problem"}
          </span>
        </p>
        {result.detail && <p className="text-xs text-slate-500">{result.detail}</p>}
      </div>
    </li>
  );
}

export function BackendStatus() {
  const health = useAsync((signal) => api.health(signal));
  const tools = useAsync((signal) => api.systemStatus(signal));

  const reload = () => {
    health.reload();
    tools.reload();
  };

  return (
    <section aria-labelledby="status-heading" className="rounded-md border border-slate-200 p-5">
      <div className="flex items-center justify-between">
        <h2 id="status-heading" className="text-base font-semibold text-sapphire-700">
          System status
        </h2>
        <button
          type="button"
          onClick={reload}
          className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs text-slate-600 hover:bg-sapphire-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Refresh
        </button>
      </div>

      {health.loading && <p className="mt-3 text-sm text-slate-500">Checking backend…</p>}
      {health.error && (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {health.error}
        </p>
      )}

      {health.data && (
        <>
          <p className="mt-3 text-sm">
            Backend:{" "}
            <strong className={health.data.status === "ok" ? "text-emerald-700" : "text-amber-700"}>
              {health.data.status === "ok" ? "running" : "degraded"}
            </strong>{" "}
            <span className="text-slate-500">
              ({health.data.app} v{health.data.version})
            </span>
          </p>
          <ul className="mt-2 divide-y divide-slate-100">
            <Row label="Database" result={health.data.checks.database ?? { ok: false }} />
            <Row label="Data directory" result={health.data.checks.data_dir ?? { ok: false }} />
          </ul>
        </>
      )}

      {tools.data && (
        <>
          <h3 className="mt-4 text-sm font-semibold text-slate-700">Optional tools</h3>
          <ul className="mt-1 divide-y divide-slate-100">
            {Object.entries(tools.data.tools).map(([key, result]) => (
              <Row key={key} label={TOOL_LABELS[key] ?? key} result={result} optional />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
