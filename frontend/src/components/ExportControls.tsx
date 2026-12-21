import { Download } from "lucide-react";
import { useState } from "react";

const FORMATS = [
  { id: "md", label: "Markdown" },
  { id: "docx", label: "Word (DOCX)" },
  { id: "pdf", label: "PDF" },
] as const;

type FormatId = (typeof FORMATS)[number]["id"];

export function ExportControls({ noteId }: { noteId: number }) {
  const [selected, setSelected] = useState<Set<FormatId>>(new Set(["md"]));

  function toggle(id: FormatId) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function download() {
    // One download per selected format. Browsers may ask permission for multiple downloads.
    for (const format of selected) {
      const link = document.createElement("a");
      link.href = `/api/notes/${noteId}/export?format=${format}`;
      link.download = "";
      document.body.appendChild(link);
      link.click();
      link.remove();
    }
  }

  return (
    <fieldset className="flex flex-wrap items-center gap-4 rounded border border-slate-200 p-3 text-sm">
      <legend className="px-1 text-xs font-medium text-slate-600">Export</legend>
      {FORMATS.map((f) => (
        <label key={f.id} className="flex items-center gap-2">
          <input type="checkbox" checked={selected.has(f.id)} onChange={() => toggle(f.id)} />
          {f.label}
        </label>
      ))}
      <button
        type="button"
        onClick={download}
        disabled={selected.size === 0}
        className="ml-auto inline-flex items-center gap-2 rounded bg-brand-700 px-4 py-2 font-medium text-white disabled:opacity-50"
      >
        <Download className="h-4 w-4" aria-hidden /> Export selected
      </button>
    </fieldset>
  );
}
