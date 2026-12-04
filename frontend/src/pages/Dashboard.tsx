import { BackendStatus } from "../features/system/BackendStatus";

export function Dashboard() {
  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-semibold text-sapphire-700">Dashboard</h1>
      <p className="mt-1 text-sm text-slate-600">
        Recall turns YouTube videos into source-faithful study notes. Video statistics will appear
        here once transcript processing is built (Milestone 2 onward).
      </p>
      <div className="mt-6">
        <BackendStatus />
      </div>
    </div>
  );
}
