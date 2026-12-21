import {
  BookOpen,
  Home,
  Info,
  ListChecks,
  Menu,
  Play,
  Settings,
  X,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { StatusPill } from "./StatusPill";

const PRIMARY: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/", label: "Dashboard", icon: Home },
  { to: "/generate", label: "Generate Notes", icon: Play },
  { to: "/library", label: "My Library", icon: BookOpen },
  { to: "/queue", label: "Processing Queue", icon: ListChecks },
];
const SECONDARY: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/settings", label: "Settings", icon: Settings },
  { to: "/about", label: "About", icon: Info },
];

function Logo() {
  return (
    <span className="flex items-center gap-2 text-xl font-semibold text-brand-800">
      <Play className="h-7 w-7 text-brand-600" strokeWidth={1.75} aria-hidden />
      Recall
    </span>
  );
}

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  const link = (item: (typeof PRIMARY)[number]) => (
    <li key={item.to}>
      <NavLink
        to={item.to}
        end={item.to === "/"}
        onClick={onNavigate}
        className={({ isActive }) =>
          `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${
            isActive ? "bg-brand-100 font-medium text-brand-800" : "text-slate-700 hover:bg-brand-50"
          }`
        }
      >
        <item.icon className="h-[18px] w-[18px]" aria-hidden />
        {item.label}
      </NavLink>
    </li>
  );
  return (
    <>
      <ul className="space-y-1">{PRIMARY.map(link)}</ul>
      <hr className="my-4 border-slate-200" />
      <ul className="space-y-1">{SECONDARY.map(link)}</ul>
    </>
  );
}

export function Layout() {
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <header className="flex items-center justify-between border-b border-slate-200 px-4 py-3 md:hidden">
        <Logo />
        <button
          type="button"
          onClick={() => setMenuOpen((o) => !o)}
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          aria-expanded={menuOpen}
          className="rounded p-2 text-slate-700"
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>
      {menuOpen && (
        <nav aria-label="Main (mobile)" className="border-b border-slate-200 bg-brand-50 p-4 md:hidden">
          <NavItems onNavigate={() => setMenuOpen(false)} />
        </nav>
      )}

      <nav
        aria-label="Main"
        className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col justify-between border-r border-slate-200 bg-[radial-gradient(circle_at_20%_100%,var(--color-brand-100),transparent_60%)] p-5 md:flex"
      >
        <div>
          <div className="mb-8 px-2">
            <Logo />
          </div>
          <NavItems />
        </div>
        <StatusPill />
      </nav>
      <main className="min-w-0 flex-1 p-5 md:p-10">
        <Outlet />
      </main>
    </div>
  );
}
