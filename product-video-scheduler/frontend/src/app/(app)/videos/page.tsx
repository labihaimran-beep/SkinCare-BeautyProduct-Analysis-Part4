"use client";
import { useState } from "react";
import ScheduleModal from "@/components/ScheduleModal";
import { EditVideoModal, PreviewModal, ThumbnailModal, UploadVideoModal } from "@/components/VideoModals";
import { Button, Card, Empty, ErrorBox, Loading, PageHeader, StatusBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtBytes, fmtDateTime } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Project, Video } from "@/lib/types";

type Modal = { kind: "upload" } | { kind: "preview" | "edit" | "thumb" | "schedule"; video: Video } | null;

export default function VideosPage() {
  const videos = useLoad(() => api.get<Video[]>("/videos"), 15000);
  const projects = useLoad(() => api.get<Project[]>("/projects"));
  const [modal, setModal] = useState<Modal>(null);
  const [filter, setFilter] = useState("");
  const toast = useToast();
  const list = (videos.data ?? []).filter((v) => !filter || (filter === "none" ? !v.project_id : String(v.project_id) === filter));

  async function del(v: Video) {
    if (!confirm(`Delete “${v.title}”? The file is removed from storage.`)) return;
    try { await api.del(`/videos/${v.id}`); toast("Video deleted"); videos.reload(); } catch (e: any) { toast(e.message, "err"); }
  }
  const proj = (v: Video) => projects.data?.find((p) => p.id === v.project_id);
  const done = () => { videos.reload(); projects.reload(); };

  return (
    <>
      <PageHeader title="Videos" subtitle="Your finished product videos. Preview, organise and schedule them." action={<Button onClick={() => setModal({ kind: "upload" })}>+ Upload video</Button>} />
      <ErrorBox message={videos.error} />
      {videos.loading ? <Loading /> : (
        <>
          {(projects.data?.length ?? 0) > 0 && (
            <div className="mb-4 flex items-center gap-2 text-sm">
              <label htmlFor="pf" className="text-slate-600">Project:</label>
              <select id="pf" value={filter} onChange={(e) => setFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-2 py-1">
                <option value="">All</option><option value="none">No project</option>{projects.data!.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
          )}
          {list.length === 0 ? <Empty title="No videos here yet">Upload a video you generated with any external tool.</Empty> : (
            <div className="grid gap-4 md:grid-cols-2">
              {list.map((v) => (
                <Card key={v.id} className="flex gap-4 p-4">
                  <button onClick={() => setModal({ kind: "preview", video: v })} aria-label={`Preview ${v.title}`} className="relative h-24 w-40 shrink-0 overflow-hidden rounded-lg bg-slate-900">
                    {v.thumbnail_url && /* eslint-disable-next-line @next/next/no-img-element */ <img src={v.thumbnail_url} alt="" className="h-full w-full object-cover" />}
                    <span className="absolute inset-0 flex items-center justify-center text-2xl text-white/90">▶</span>
                  </button>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-semibold text-slate-900">{v.title}</div>
                    <div className="truncate text-xs text-slate-500">{v.project_name ?? "No project"} · {fmtBytes(v.size)} · {v.privacy} · {fmtDateTime(v.created_at)}</div>
                    {v.active_post_status && <div className="mt-1"><StatusBadge status={v.active_post_status} /></div>}
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <Button small onClick={() => setModal({ kind: "schedule", video: v })} disabled={!!v.active_post_status}>Schedule</Button>
                      <Button small variant="secondary" onClick={() => setModal({ kind: "edit", video: v })}>Edit</Button>
                      <Button small variant="secondary" onClick={() => setModal({ kind: "thumb", video: v })}>Thumbnail</Button>
                      <Button small variant="ghost" className="!text-red-600" onClick={() => del(v)}>Delete</Button>
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
      {modal?.kind === "upload" && <UploadVideoModal projects={projects.data ?? []} onClose={() => setModal(null)} onDone={done} />}
      {modal?.kind === "preview" && <PreviewModal video={modal.video} onClose={() => setModal(null)} />}
      {modal?.kind === "edit" && <EditVideoModal video={modal.video} projects={projects.data ?? []} onClose={() => setModal(null)} onDone={done} />}
      {modal?.kind === "thumb" && <ThumbnailModal video={modal.video} project={proj(modal.video)} onClose={() => setModal(null)} onDone={done} />}
      {modal?.kind === "schedule" && <ScheduleModal video={modal.video} onClose={() => setModal(null)} onDone={done} />}
    </>
  );
}
