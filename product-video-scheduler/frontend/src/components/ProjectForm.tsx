"use client";
import { useState } from "react";
import { Button, ErrorBox, Field, Input, Textarea } from "@/components/ui";
import { stringToTags, tagsToString } from "@/lib/format";
import type { Project } from "@/lib/types";

export interface ProjectValues { name: string; brand: string; category: string; product_url: string; title: string; description: string; tags: string[] }

export default function ProjectForm({ initial, submitLabel, onSubmit }: { initial?: Project; submitLabel: string; onSubmit: (v: ProjectValues) => Promise<void> }) {
  const [v, setV] = useState({ name: initial?.name ?? "", brand: initial?.brand ?? "", category: initial?.category ?? "", product_url: initial?.product_url ?? "", title: initial?.title ?? "", description: initial?.description ?? "", tags: tagsToString(initial?.tags ?? []) });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof v) => (e: React.ChangeEvent<any>) => setV({ ...v, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError(null);
    try { await onSubmit({ ...v, tags: stringToTags(v.tags) }); } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Product name"><Input required maxLength={120} value={v.name} onChange={set("name")} /></Field>
        <Field label="Brand"><Input maxLength={120} value={v.brand} onChange={set("brand")} /></Field>
        <Field label="Category"><Input maxLength={120} value={v.category} onChange={set("category")} placeholder="e.g. Skincare" /></Field>
        <Field label="Product link"><Input type="url" maxLength={500} value={v.product_url} onChange={set("product_url")} placeholder="https://…" /></Field>
      </div>
      <Field label="Default YouTube title" hint="Used as the starting title for videos in this project (max 100 characters)"><Input maxLength={100} value={v.title} onChange={set("title")} /></Field>
      <Field label="Default description"><Textarea rows={4} maxLength={5000} value={v.description} onChange={set("description")} /></Field>
      <Field label="Tags" hint="Comma separated"><Input value={v.tags} onChange={set("tags")} placeholder="serum, skincare, glow" /></Field>
      <ErrorBox message={error} />
      <div className="flex justify-end"><Button type="submit" disabled={busy}>{busy ? "Saving…" : submitLabel}</Button></div>
    </form>
  );
}
