"use client";
import { useState } from "react";
import { Button, ErrorBox, Field, Input, Modal, Select, Textarea, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { localInputToISO, stringToTags, tagsToString, toLocalInput, tzName } from "@/lib/format";
import type { Post, Privacy, Video } from "@/lib/types";

/** Create a scheduled post for `video`, or edit an existing `post`. */
export default function ScheduleModal({ video, post, onClose, onDone }: {
  video?: Pick<Video, "id" | "title" | "description" | "tags" | "privacy">;
  post?: Post; onClose: () => void; onDone: () => void;
}) {
  const toast = useToast();
  const base = post ?? video!;
  const [when, setWhen] = useState(toLocalInput(post ? post.scheduled_at : new Date(Date.now() + 10 * 60000)));
  const [showOverrides, setShowOverrides] = useState(false);
  const [title, setTitle] = useState(post ? post.title : video!.title);
  const [description, setDescription] = useState(post ? post.description : video!.description);
  const [tags, setTags] = useState(tagsToString(base.tags));
  const [privacy, setPrivacy] = useState<Privacy>(base.privacy);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!when) return setError("Pick a date and time");
    setBusy(true); setError(null);
    try {
      const scheduled_at = localInputToISO(when);
      if (post) {
        await api.patch(`/posts/${post.id}`, { scheduled_at, title, description, tags: stringToTags(tags), privacy });
        toast("Schedule updated");
      } else {
        const body: Record<string, unknown> = { video_id: video!.id, scheduled_at };
        if (title !== video!.title) body.title = title;
        if (description !== video!.description) body.description = description;
        if (tags !== tagsToString(video!.tags)) body.tags = stringToTags(tags);
        if (privacy !== video!.privacy) body.privacy = privacy;
        await api.post("/posts", body);
        toast("Scheduled. It will publish automatically.");
      }
      onDone(); onClose();
    } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <Modal title={post ? "Edit scheduled post" : `Schedule “${video!.title}”`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Publish at" hint={`Your local time (${tzName()}). The server publishes it at this moment, even if you close the browser.`}>
          <Input type="datetime-local" required value={when} onChange={(e) => setWhen(e.target.value)} />
        </Field>
        <button type="button" onClick={() => setShowOverrides((s) => !s)} className="text-sm font-medium text-brand-600 hover:underline">
          {showOverrides ? "Hide" : "Customise"} YouTube title, description, tags and visibility for this post
        </button>
        {showOverrides && (
          <div className="space-y-3 rounded-lg bg-slate-50 p-3">
            <Field label="YouTube title"><Input required maxLength={100} value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
            <Field label="Description"><Textarea rows={4} maxLength={5000} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
            <Field label="Tags" hint="Comma separated"><Input value={tags} onChange={(e) => setTags(e.target.value)} /></Field>
            <Field label="Visibility">
              <Select value={privacy} onChange={(e) => setPrivacy(e.target.value as Privacy)}>
                <option value="public">Public</option><option value="unlisted">Unlisted</option><option value="private">Private</option>
              </Select>
            </Field>
          </div>
        )}
        <ErrorBox message={error} />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : post ? "Save changes" : "Schedule"}</Button>
        </div>
      </form>
    </Modal>
  );
}
