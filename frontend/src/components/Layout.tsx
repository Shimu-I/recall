import {
  BookOpen,
  FilePlus2,
  Info,
  LayoutDashboard,
  ListChecks,
  Settings,
  type LucideIcon,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

const NAV: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/generate", label: "Generate Notes", icon: FilePlus2 },
  { to: "/library", label: "My Library", icon: BookOpen },
  { to: "/queue", label: "Processing Queue", icon: ListChecks },
  { to: "/settings", label: "Settings", icon: Settings },
  { to: "/about", label: "About", icon: Info },
];

export function Layout() {
  return (
    <div className="flex min-h-screen">
      <nav aria-label="Main" className="w-56 shrink-0 border-r border-slate-200 bg-sapphire-50 p-4">
        <p className="mb-6 px-2 text-lg font-semibold text-sapphire-700">Recall</p>
        <ul className="space-y-1">
          {NAV.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded px-2 py-2 text-sm ${
                    isActive
                      ? "bg-sapphire-100 font-medium text-sapphire-700"
                      : "text-slate-700 hover:bg-sapphire-100/60"
                  }`
                }
              >
                <Icon className="h-4 w-4" aria-hidden />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <main className="flex-1 p-8">
        <Outlet />
      </main>
    </div>
  );
}
