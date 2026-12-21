import { MoreVertical } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

export function RowMenu({ noteId, title }: { noteId: number; title: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  const item = "block w-full px-3 py-2 text-left text-sm text-slate-700 hover:bg-brand-50";
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-label={`Actions for ${title}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="rounded p-1.5 text-slate-500 hover:bg-brand-50"
      >
        <MoreVertical className="h-4 w-4" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-10 mt-1 w-48 rounded-lg border border-slate-200 bg-white py-1 shadow-sm">
          <Link role="menuitem" to={`/library/${noteId}`} className={item}>
            Open notes
          </Link>
          {(
            [
              ["md", "Download Markdown"],
              ["docx", "Download Word"],
              ["pdf", "Download PDF"],
            ] as const
          ).map(([format, label]) => (
            <a key={format} role="menuitem" href={`/api/notes/${noteId}/export?format=${format}`} download className={item}>
              {label}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
