"use client";
import { useRef, useState } from "react";
import { Button, ErrorBox, Field, Input, Modal, Select, Textarea, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtBytes, stringToTags, tagsToString } from "@/lib/format";
import type { Privacy, Project, Video } from "@/lib/types";

const CATEGORIES: [string, string][] = [["22", "People & Blogs"], ["26", "Howto & Style"], ["28", "Science & Technology"], ["24", "Entertainment"], ["27", "Education"], ["23", "Comedy"], ["17", "Sports"]];

export function UploadVideoModal({ projects, defaultProjectId, onClose, onDone }: { projects: Project[]; defaultProjectId?: number; onClose: () => void; onDone: () => void }) {
  const toast = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [projectId, setProjectId] = useState<string>(defaultProjectId ? String(defaultProjectId) : "");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState("");
  const [privacy, setPrivacy] = useState<Privacy>("public");
  const [category, setCategory] = useState("22");
  const [kids, setKids] = useState(false);
  const [pct, setPct] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  function pickProject(id: string) {
    setProjectId(id);
    const p = projects.find((x) => String(x.id) === id);
    if (p) { if (!title) setTitle(p.title || p.name); if (!description) setDescription(p.description); if (!tags) setTags(tagsToString(p.tags)); }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return setError("Choose a video file");
    setError(null); setPct(0);
    const f = new FormData();
    f.append("file", file); f.append("title", title); f.append("description", description); f.append("tags", tags);
    f.append("privacy", privacy); f.append("category_id", category); f.append("made_for_kids", String(kids));
    if (projectId) f.append("project_id", projectId);
    try { await api.upload("/videos", f, setPct); toast("Video uploaded"); onDone(); onClose(); }
    catch (err: any) { setError(err.message); setPct(null); }
  }
  const busy = pct !== null;
  return (
    <Modal title="Upload video" onClose={busy ? () => {} : onClose} wide>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Video file" hint="MP4, MOV, WebM, MKV or AVI. Generate it with any external video tool, then upload it here.">
          <Input type="file" accept="video/*" required disabled={busy} onChange={(e) => { const f = e.target.files?.[0] ?? null; setFile(f); if (f && !title) setTitle(f.name.replace(/\.[^.]+$/, "")); }} />
        </Field>
        {file && <p className="text-xs text-slate-500">{file.name} · {fmtBytes(file.size)}</p>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Project (optional)"><Select value={projectId} disabled={busy} onChange={(e) => pickProject(e.target.value)}><option value="">No project</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
          <Field label="Visibility"><Select value={privacy} disabled={busy} onChange={(e) => setPrivacy(e.target.value as Privacy)}><option value="public">Public</option><option value="unlisted">Unlisted</option><option value="private">Private</option></Select></Field>
        </div>
        <Field label="YouTube title"><Input required maxLength={100} disabled={busy} value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
        <Field label="Description"><Textarea rows={4} maxLength={5000} disabled={busy} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Tags" hint="Comma separated"><Input disabled={busy} value={tags} onChange={(e) => setTags(e.target.value)} /></Field>
          <Field label="Category"><Select value={category} disabled={busy} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></Field>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={kids} disabled={busy} onChange={(e) => setKids(e.target.checked)} /> This video is made for kids</label>
        {busy && <div><div className="h-2 overflow-hidden rounded bg-slate-200"><div className="h-full bg-brand-600 transition-all" style={{ width: `${pct}%` }} /></div><p className="mt-1 text-xs text-slate-500">{pct === 100 ? "Saving to storage…" : `Uploading ${pct}%`}</p></div>}
        <ErrorBox message={error} />
        <div className="flex justify-end gap-2"><Button type="button" variant="secondary" disabled={busy} onClick={onClose}>Cancel</Button><Button type="submit" disabled={busy}>{busy ? "Uploading…" : "Upload"}</Button></div>
      </form>
    </Modal>
  );
}

export function EditVideoModal({ video, projects, onClose, onDone }: { video: Video; projects: Project[]; onClose: () => void; onDone: () => void }) {
  const toast = useToast();
  const [title, setTitle] = useState(video.title);
  const [description, setDescription] = useState(video.description);
  const [tags, setTags] = useState(tagsToString(video.tags));
  const [privacy, setPrivacy] = useState<Privacy>(video.privacy);
  const [projectId, setProjectId] = useState(video.project_id ? String(video.project_id) : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError(null);
    try {
      const body: Record<string, unknown> = { title, description, tags: stringToTags(tags), privacy };
      if (projectId) body.project_id = Number(projectId); else if (video.project_id) body.clear_project = true;
      await api.patch(`/videos/${video.id}`, body); toast("Video updated"); onDone(); onClose();
    } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <Modal title="Edit video" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="YouTube title"><Input required maxLength={100} value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
        <Field label="Description"><Textarea rows={4} maxLength={5000} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <Field label="Tags" hint="Comma separated"><Input value={tags} onChange={(e) => setTags(e.target.value)} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Visibility"><Select value={privacy} onChange={(e) => setPrivacy(e.target.value as Privacy)}><option value="public">Public</option><option value="unlisted">Unlisted</option><option value="private">Private</option></Select></Field>
          <Field label="Project"><Select value={projectId} onChange={(e) => setProjectId(e.target.value)}><option value="">No project</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        </div>
        <ErrorBox message={error} />
        <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save"}</Button></div>
      </form>
    </Modal>
  );
}

export function ThumbnailModal({ video, project, onClose, onDone }: { video: Video; project?: Project; onClose: () => void; onDone: () => void }) {
  const toast = useToast();
  const ref = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function run(fn: () => Promise<unknown>, msg: string) {
    setBusy(true); setError(null);
    try { await fn(); toast(msg); onDone(); onClose(); } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  }
  return (
    <Modal title="Video thumbnail" onClose={onClose}>
      <p className="mb-3 text-sm text-slate-500">Any image is resized to 1280×720 JPEG for YouTube. Setting a custom thumbnail requires a verified YouTube channel; if YouTube refuses, the video is still published and the post shows a warning.</p>
      {video.thumbnail_url && <div className="mb-4">{/* eslint-disable-next-line @next/next/no-img-element */}<img src={video.thumbnail_url} alt="Current thumbnail" className="w-full max-w-sm rounded-lg border" /></div>}
      <input ref={ref} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) { const fd = new FormData(); fd.append("file", f); run(() => api.upload(`/videos/${video.id}/thumbnail`, fd), "Thumbnail set"); } }} />
      <div className="mb-4 flex gap-2"><Button disabled={busy} onClick={() => ref.current?.click()}>Upload image</Button>{video.thumbnail_url && <Button variant="secondary" disabled={busy} onClick={() => run(() => api.del(`/videos/${video.id}/thumbnail`), "Thumbnail removed")}>Remove</Button>}</div>
      {project && project.images.length > 0 && (
        <>
          <p className="mb-2 text-sm font-medium text-slate-700">Or pick one of “{project.name}” photos</p>
          <div className="grid grid-cols-3 gap-2">
            {project.images.map((img) => (
              <button key={img.id} disabled={busy} onClick={() => run(() => api.post(`/videos/${video.id}/thumbnail/from-image/${img.id}`), "Thumbnail set")} className="overflow-hidden rounded-lg border hover:ring-2 hover:ring-brand-500">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={img.url ?? ""} alt={img.angle} className="h-20 w-full object-cover" /><span className="block bg-slate-50 py-0.5 text-xs text-slate-600">{img.angle}</span>
              </button>
            ))}
          </div>
        </>
      )}
      <div className="mt-3"><ErrorBox message={error} /></div>
    </Modal>
  );
}

export function PreviewModal({ video, onClose }: { video: Video; onClose: () => void }) {
  return (
    <Modal title={video.title} onClose={onClose} wide>
      <video src={video.playback_url ?? undefined} poster={video.thumbnail_url ?? undefined} controls autoPlay className="max-h-[60vh] w-full rounded-lg bg-black" />
      <p className="mt-3 text-sm text-slate-500">{video.filename} · {fmtBytes(video.size)} · {video.privacy}</p>
    </Modal>
  );
}
