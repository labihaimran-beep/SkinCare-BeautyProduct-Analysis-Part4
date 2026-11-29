"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { Loading, cx } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useLoad } from "@/lib/hooks";
import type { YouTubeStatus } from "@/lib/types";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: "▦" },
  { href: "/projects", label: "Projects", icon: "▣" },
  { href: "/videos", label: "Videos", icon: "▶" },
  { href: "/schedule", label: "Schedule", icon: "◷" },
  { href: "/settings", label: "YouTube", icon: "⚙" },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();
  const yt = useLoad(() => api.get<YouTubeStatus>("/youtube/status"), 30000);

  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  if (loading || !user) return <Loading />;

  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-slate-200 bg-white md:fixed md:inset-y-0 md:w-56 md:border-b-0 md:border-r">
        <div className="flex items-center gap-2 px-4 py-4 text-lg font-semibold text-slate-900">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">▶</span> VideoScheduler
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col md:pb-0">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} className={cx("flex items-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium", path.startsWith(n.href) ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100")}>
              <span aria-hidden>{n.icon}</span>{n.label}
            </Link>
          ))}
        </nav>
        <div className="hidden px-4 py-4 text-xs text-slate-500 md:absolute md:bottom-0 md:block md:w-full">
          <div className="truncate font-medium text-slate-700">{user.name}</div>
          <div className="truncate">{user.email}</div>
          <button onClick={logout} className="mt-2 text-brand-600 hover:underline">Log out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 md:ml-56">
        {yt.data?.mode === "mock" && (
          <div className="bg-amber-100 px-4 py-2 text-center text-sm text-amber-900">
            Demo mode: YouTube is simulated, so nothing is really uploaded. Set <code>YOUTUBE_MODE=real</code> on the server to publish for real.
          </div>
        )}
        <div className="mx-auto max-w-6xl p-4 md:p-8">{children}</div>
        <div className="p-4 text-center md:hidden"><button onClick={logout} className="text-sm text-brand-600">Log out ({user.email})</button></div>
      </main>
    </div>
  );
}
