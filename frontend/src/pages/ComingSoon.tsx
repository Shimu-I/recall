export function ComingSoon({ title, milestone }: { title: string; milestone: string }) {
  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-semibold text-sapphire-700">{title}</h1>
      <p className="mt-2 text-sm text-slate-600">This page is not built yet. Planned for {milestone}.</p>
    </div>
  );
}
