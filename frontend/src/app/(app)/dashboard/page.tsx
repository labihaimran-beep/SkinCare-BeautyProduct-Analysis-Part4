"use client";
import Link from "next/link";
import { Card, Empty, ErrorBox, Loading, PageHeader, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Dashboard, Post, PostStatus } from "@/lib/types";

const CARDS: { key: PostStatus; label: string; color: string }[] = [
  { key: "scheduled", label: "Scheduled", color: "text-blue-600" },
  { key: "pending", label: "Pending (uploading)", color: "text-amber-600" },
  { key: "success", label: "Published", color: "text-green-600" },
  { key: "failed", label: "Failed", color: "text-red-600" },
];

function PostRow({ p, showError }: { p: Post; showError?: boolean }) {
  return (
    <li className="flex items-start justify-between gap-3 py-2.5">
      <div className="min-w-0">
        <div className="truncate text-sm font-medium text-slate-800">{p.title || p.video_title}</div>
        <div className="text-xs text-slate-500">{p.status === "success" ? `Published ${fmtDateTime(p.published_at)}` : fmtDateTime(p.scheduled_at)}</div>
        {showError && p.last_error && <div className="mt-1 text-xs text-red-600">{p.last_error}</div>}
      </div>
      {p.youtube_url ? <a href={p.youtube_url} target="_blank" rel="noreferrer" className="shrink-0 text-sm font-medium text-brand-600 hover:underline">Watch ↗</a> : <StatusBadge status={p.status} retry={p.attempts > 0} />}
    </li>
  );
}

function Section({ title, href, items, empty, showError }: { title: string; href: string; items: Post[]; empty: string; showError?: boolean }) {
  return (
    <Card className="p-5">
      <div className="mb-2 flex items-center justify-between"><h2 className="font-semibold text-slate-900">{title}</h2><Link href={href} className="text-sm text-brand-600 hover:underline">View all</Link></div>
      {items.length ? <ul className="divide-y divide-slate-100">{items.map((p) => <PostRow key={p.id} p={p} showError={showError} />)}</ul> : <p className="py-4 text-sm text-slate-500">{empty}</p>}
    </Card>
  );
}

export default function DashboardPage() {
  const { data, error, loading } = useLoad(() => api.get<Dashboard>("/dashboard"), 10000);
  if (loading) return <Loading />;
  if (!data) return <ErrorBox message={error} />;
  const empty = data.totals.videos === 0;
  return (
    <>
      <PageHeader title="Dashboard" subtitle="Everything that is scheduled, uploading, published or failed. Updates automatically." />
      {!data.youtube.connected && (
        <Card className="mb-6 border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          {data.youtube.channel?.status === "needs_reauth" ? "YouTube access expired." : "No YouTube channel connected yet."}{" "}
          <Link href="/settings" className="font-semibold underline">Connect YouTube</Link> so scheduled videos can be published.
        </Card>
      )}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {CARDS.map((c) => (
          <Link key={c.key} href={`/schedule?status=${c.key}`}>
            <Card className="p-5 transition hover:shadow-md"><div className={`text-3xl font-semibold ${c.color}`}>{data.counts[c.key]}</div><div className="mt-1 text-sm text-slate-500">{c.label}</div></Card>
          </Link>
        ))}
      </div>
      <p className="mt-3 text-sm text-slate-500">{data.totals.projects} project(s) · {data.totals.images} image(s) · {data.totals.videos} video(s)</p>
      {empty && (
        <div className="mt-6"><Empty title="Get started in three steps">1) <Link className="text-brand-600 underline" href="/projects">Create a project</Link> and add product photos · 2) <Link className="text-brand-600 underline" href="/videos">Upload a finished video</Link> · 3) Connect YouTube and pick a publish time.</Empty></div>
      )}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Section title="Upcoming" href="/schedule?status=scheduled" items={data.upcoming} empty="Nothing scheduled." />
        <Section title="Recently published" href="/schedule?status=success" items={data.recent_published} empty="No published videos yet." />
        <Section title="Failed uploads" href="/schedule?status=failed" items={data.recent_failed} empty="No failures." showError />
      </div>
    </>
  );
}
