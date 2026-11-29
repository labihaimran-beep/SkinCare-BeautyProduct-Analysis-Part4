"use client";
import { useEffect, useState } from "react";
import ScheduleModal from "@/components/ScheduleModal";
import { Button, Card, Empty, ErrorBox, Loading, PageHeader, StatusBadge, cx, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime, tzName } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Post, PostStatus } from "@/lib/types";

const TABS: { key: "all" | PostStatus; label: string }[] = [
  { key: "all", label: "All" }, { key: "scheduled", label: "Scheduled" }, { key: "pending", label: "Pending" },
  { key: "success", label: "Published" }, { key: "failed", label: "Failed" },
];

export default function SchedulePage() {
  const posts = useLoad(() => api.get<Post[]>("/posts"), 8000);
  const [tab, setTab] = useState<"all" | PostStatus>("all");
  const [editing, setEditing] = useState<Post | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const toast = useToast();

  useEffect(() => {
    const s = new URLSearchParams(window.location.search).get("status");
    if (s && TABS.some((t) => t.key === s)) setTab(s as PostStatus);
  }, []);

  const all = posts.data ?? [];
  const shown = tab === "all" ? all : all.filter((p) => p.status === tab);
  const count = (k: string) => (k === "all" ? all.length : all.filter((p) => p.status === k).length);

  async function act(p: Post, fn: () => Promise<unknown>, msg: string) {
    setBusyId(p.id);
    try { await fn(); toast(msg); posts.reload(); } catch (e: any) { toast(e.message, "err"); } finally { setBusyId(null); }
  }
  const remove = (p: Post) => {
    const note = p.status === "success" ? "This removes the record only; the YouTube video stays online." : "The video will not be published.";
    if (confirm(`Delete this entry? ${note}`)) act(p, () => api.del(`/posts/${p.id}`), "Deleted");
  };

  return (
    <>
      <PageHeader title="Schedule" subtitle={`Times are shown in your local time (${tzName()}). This page refreshes automatically.`} />
      <div className="mb-4 flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button key={t.key} onClick={() => setTab(t.key)} className={cx("rounded-full px-3 py-1 text-sm font-medium", tab === t.key ? "bg-brand-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50")}>
            {t.label} <span className="opacity-70">{count(t.key)}</span>
          </button>
        ))}
      </div>
      <ErrorBox message={posts.error} />
      {posts.loading ? <Loading /> : shown.length === 0 ? (
        <Empty title="Nothing here">To schedule a video, open <b>Videos</b> and press <b>Schedule</b>.</Empty>
      ) : (
        <div className="space-y-3">
          {shown.map((p) => (
            <Card key={p.id} className="flex flex-col gap-3 p-4 sm:flex-row">
              <div className="h-20 w-36 shrink-0 overflow-hidden rounded-lg bg-slate-200">{p.thumbnail_url && /* eslint-disable-next-line @next/next/no-img-element */ <img src={p.thumbnail_url} alt="" className="h-full w-full object-cover" />}</div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2"><span className="truncate font-semibold text-slate-900">{p.title}</span><StatusBadge status={p.status} retry={p.attempts > 0} /><span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">{p.privacy}</span></div>
                <div className="mt-1 text-sm text-slate-600">
                  {p.status === "success" ? <>Published {fmtDateTime(p.published_at)}</> : <>{p.status === "failed" ? "Was due" : "Publishes"} {fmtDateTime(p.status === "scheduled" && p.attempts > 0 ? p.next_run_at : p.scheduled_at)}</>}
                  {p.attempts > 0 && p.status !== "success" && <span className="text-slate-400"> · attempt {p.attempts}/{p.max_attempts}</span>}
                </div>
                {p.youtube_url && <a href={p.youtube_url} target="_blank" rel="noreferrer" className="mt-1 inline-block break-all text-sm font-medium text-brand-600 hover:underline">{p.youtube_url} ↗</a>}
                {p.last_error && p.status !== "success" && <div className="mt-1 rounded bg-red-50 px-2 py-1 text-xs text-red-700">{p.last_error}</div>}
                {p.warning && <div className="mt-1 rounded bg-amber-50 px-2 py-1 text-xs text-amber-800">{p.warning}</div>}
              </div>
              <div className="flex shrink-0 flex-wrap items-start gap-1.5 sm:flex-col">
                {(p.status === "scheduled" || p.status === "failed") && <Button small variant="secondary" onClick={() => setEditing(p)}>{p.status === "failed" ? "Reschedule" : "Edit"}</Button>}
                {p.status === "scheduled" && <Button small disabled={busyId === p.id} onClick={() => act(p, () => api.post(`/posts/${p.id}/publish-now`), "Publishing started")}>Publish now</Button>}
                {p.status === "failed" && p.video_id !== null && <Button small disabled={busyId === p.id} onClick={() => act(p, () => api.post(`/posts/${p.id}/retry`), "Retrying")}>Retry</Button>}
                {p.status !== "pending" && <Button small variant="ghost" className="!text-red-600" disabled={busyId === p.id} onClick={() => remove(p)}>Delete</Button>}
              </div>
            </Card>
          ))}
        </div>
      )}
      {editing && <ScheduleModal post={editing} onClose={() => setEditing(null)} onDone={posts.reload} />}
    </>
  );
}
