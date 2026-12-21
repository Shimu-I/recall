import { Play } from "lucide-react";

export function Thumb({ url, className = "h-12 w-20" }: { url: string | null; className?: string }) {
  if (url) return <img src={url} alt="" className={`${className} shrink-0 rounded object-cover`} />;
  return (
    <span className={`${className} flex shrink-0 items-center justify-center rounded bg-brand-100 text-brand-600`} aria-hidden>
      <Play className="h-4 w-4" />
    </span>
  );
}
