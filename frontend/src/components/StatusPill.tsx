import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";

/** Sidebar footer: whether the local model setup is ready, with details on demand. */
export function StatusPill() {
  const [open, setOpen] = useState(false);
  const info = useAsync((signal) => api.getSettings(signal));
  const data = info.data;
  const ready = !!data && data.ollama_reachable && data.model_installed;
  const label = info.error
    ? "Backend offline"
    : !data
      ? "Checking…"
      : ready
        ? "Local · Offline ready"
        : "Setup needed";
  return (
    <div className="text-xs">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 rounded-lg border border-brand-100 bg-white px-3 py-2 text-left text-slate-700"
      >
        <span className={`h-2 w-2 rounded-full ${ready ? "bg-brand-600" : info.error ? "bg-red-500" : "bg-amber-500"}`} aria-hidden />
        <span className="flex-1">{label}</span>
        <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>
      {open && (
        <ul className="mt-2 space-y-1 rounded-lg bg-white/80 p-3 text-slate-600">
          {info.error && <li>{info.error}</li>}
          {data && (
            <>
              <li>Ollama: {data.ollama_reachable ? "running" : "not reachable (run: ollama serve)"}</li>
              <li>
                Model: {data.ollama_model} {data.model_installed ? "(installed)" : data.ollama_reachable ? `(missing: ollama pull ${data.ollama_model})` : ""}
              </li>
            </>
          )}
        </ul>
      )}
    </div>
  );
}
