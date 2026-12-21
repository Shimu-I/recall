import { useEffect, useState, type FormEvent } from "react";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";
import type { SettingsInfo } from "../types/app";

export function Settings() {
  const loaded = useAsync((signal) => api.getSettings(signal));
  const [form, setForm] = useState<SettingsInfo | null>(null);
  const [saved, setSaved] = useState<SettingsInfo | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (loaded.data) {
      setForm(loaded.data);
      setSaved(loaded.data);
    }
  }, [loaded.data]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!form) return;
    setError(null);
    try {
      const result = await api.updateSettings({
        ollama_model: form.ollama_model,
        ollama_num_ctx: form.ollama_num_ctx,
        ollama_max_output_tokens: form.ollama_max_output_tokens,
        chunk_target_words: form.chunk_target_words,
        chunk_overlap_segments: form.chunk_overlap_segments,
      });
      setForm(result);
      setSaved(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings.");
    }
  }

  const number = (key: keyof SettingsInfo, label: string, hint: string) =>
    form && (
      <label className="block text-sm">
        <span className="block font-medium">{label}</span>
        <input
          type="number"
          value={Number(form[key])}
          onChange={(e) => setForm({ ...form, [key]: Number(e.target.value) })}
          className="mt-1 w-40 rounded border border-slate-300 px-2 py-1.5"
        />
        <span className="block text-xs text-slate-500">{hint}</span>
      </label>
    );

  return (
    <div className="max-w-2xl space-y-4">
      <h1 className="text-2xl font-semibold text-brand-700">Settings</h1>
      {loaded.error && (
        <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
          {loaded.error}
        </p>
      )}
      {form && (
        <form onSubmit={onSubmit} className="space-y-5">
          <section className="space-y-2">
            <h2 className="text-sm font-semibold text-slate-700">Local model (Ollama)</h2>
            <p className="text-sm">
              {form.ollama_reachable ? (
                form.model_installed ? (
                  "Ollama is running and the selected model is installed."
                ) : (
                  <span className="text-amber-800">
                    Ollama is running, but this model is not installed. Run: <code>ollama pull {form.ollama_model}</code>
                  </span>
                )
              ) : (
                <span className="text-amber-800">Ollama is not reachable. Start it with <code>ollama serve</code>.</span>
              )}
            </p>
            <label className="block text-sm">
              <span className="block font-medium">Model</span>
              <input
                list="installed-models"
                value={form.ollama_model}
                onChange={(e) => setForm({ ...form, ollama_model: e.target.value })}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
              />
              <datalist id="installed-models">
                {form.installed_models.map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
              <span className="block text-xs text-slate-500">
                Recall never downloads models. Smaller quantized models run best on a CPU-only 16 GB machine.
              </span>
            </label>
          </section>
          <section className="grid gap-4 sm:grid-cols-2">
            {number("ollama_num_ctx", "Context length (tokens)", "1024 to 32768. Higher uses more memory.")}
            {number("ollama_max_output_tokens", "Max output tokens", "256 to 8192 per model call.")}
            {number("chunk_target_words", "Chunk size (words)", "100 to 2000. Keep well below the context length.")}
            {number("chunk_overlap_segments", "Chunk overlap (segments)", "0 to 10 caption segments repeated for context.")}
          </section>
          {error && (
            <p role="alert" className="rounded bg-red-50 p-3 text-sm text-red-800">
              {error}
            </p>
          )}
          <div className="flex items-center gap-3">
            <button type="submit" className="rounded bg-brand-700 px-4 py-2 text-sm font-medium text-white">
              Save settings
            </button>
            {saved && JSON.stringify(saved) === JSON.stringify(form) && <span className="text-xs text-slate-500">Saved. Applies to the next job.</span>}
          </div>
        </form>
      )}
    </div>
  );
}
