"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useRef, useState } from "react";
import ProjectForm from "@/components/ProjectForm";
import { Button, Card, ErrorBox, Loading, PageHeader, Select, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtBytes } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Project, Video } from "@/lib/types";

const ANGLES = ["front", "back", "left", "right", "top", "bottom", "close-up", "in use", "packaging", "other"];

export default function ProjectDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const toast = useToast();
  const project = useLoad(() => api.get<Project>(`/projects/${id}`));
  const videos = useLoad(() => api.get<Video[]>(`/videos?project_id=${id}`));
  const [angle, setAngle] = useState("front");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  if (project.loading) return <Loading />;
  const p = project.data;
  if (!p) return <ErrorBox message={project.error} />;

  async function addImages(files: FileList | null) {
    if (!files || !files.length) return;
    setUploading(true); setError(null);
    const form = new FormData();
    Array.from(files).forEach((f) => form.append("files", f));
    form.append("angle", angle);
    try { await api.upload(`/projects/${id}/images`, form); toast(`${files.length} photo(s) added`); project.reload(); }
    catch (e: any) { setError(e.message); } finally { setUploading(false); if (fileRef.current) fileRef.current.value = ""; }
  }
  async function setImgAngle(imgId: number, a: string) {
    try { await api.patch(`/projects/${id}/images/${imgId}`, { angle: a }); project.reload(); } catch (e: any) { toast(e.message, "err"); }
  }
  async function delImage(imgId: number) {
    if (!confirm("Delete this photo?")) return;
    try { await api.del(`/projects/${id}/images/${imgId}`); project.reload(); } catch (e: any) { toast(e.message, "err"); }
  }
  async function delProject() {
    if (!confirm("Delete this project and its photos? Its videos are kept.")) return;
    try { await api.del(`/projects/${id}`); router.replace("/projects"); } catch (e: any) { toast(e.message, "err"); }
  }

  return (
    <>
      <Link href="/projects" className="text-sm text-brand-600 hover:underline">← All projects</Link>
      <PageHeader title={p.name} action={<Button variant="danger" onClick={delProject}>Delete project</Button>} />

      <Card className="mb-6 p-5">
        <h2 className="mb-4 font-semibold text-slate-900">Product details</h2>
        <ProjectForm initial={p} submitLabel="Save details" onSubmit={async (v) => { await api.patch(`/projects/${id}`, v); toast("Saved"); project.reload(); }} />
      </Card>

      <Card className="mb-6 p-5">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div><h2 className="font-semibold text-slate-900">Product photos</h2><p className="text-sm text-slate-500">Upload several images from different angles (JPG, PNG or WebP, up to 10 MB each).</p></div>
          <div className="flex items-center gap-2">
            <Select value={angle} onChange={(e) => setAngle(e.target.value)} aria-label="Angle for new photos" className="!w-36">{ANGLES.map((a) => <option key={a}>{a}</option>)}</Select>
            <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" multiple hidden onChange={(e) => addImages(e.target.files)} />
            <Button disabled={uploading} onClick={() => fileRef.current?.click()}>{uploading ? "Uploading…" : "+ Add photos"}</Button>
          </div>
        </div>
        <ErrorBox message={error} />
        {p.images.length === 0 ? <p className="py-6 text-center text-sm text-slate-500">No photos yet.</p> : (
          <div className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {p.images.map((img) => (
              <div key={img.id} className="overflow-hidden rounded-lg border border-slate-200">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={img.url ?? ""} alt={`${p.name} (${img.angle})`} className="h-36 w-full object-cover" />
                <div className="space-y-1 p-2">
                  <Select value={ANGLES.includes(img.angle) ? img.angle : "other"} onChange={(e) => setImgAngle(img.id, e.target.value)} className="!py-1 !text-xs" aria-label="Angle">{ANGLES.map((a) => <option key={a}>{a}</option>)}</Select>
                  <div className="flex items-center justify-between text-xs text-slate-500"><span>{fmtBytes(img.size)}</span><button onClick={() => delImage(img.id)} className="text-red-600 hover:underline">Delete</button></div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="p-5">
        <div className="mb-3 flex items-center justify-between"><h2 className="font-semibold text-slate-900">Videos in this project</h2><Link href="/videos" className="text-sm text-brand-600 hover:underline">Upload / manage videos</Link></div>
        {videos.data && videos.data.length ? (
          <ul className="divide-y divide-slate-100">{videos.data.map((v) => <li key={v.id} className="flex justify-between py-2 text-sm"><span className="truncate">{v.title}</span><span className="text-slate-500">{fmtBytes(v.size)}</span></li>)}</ul>
        ) : <p className="text-sm text-slate-500">No videos assigned yet. When you upload a video, choose this project.</p>}
      </Card>
    </>
  );
}
