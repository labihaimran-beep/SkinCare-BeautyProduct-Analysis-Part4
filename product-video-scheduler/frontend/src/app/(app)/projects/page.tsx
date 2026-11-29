"use client";
import Link from "next/link";
import { useState } from "react";
import ProjectForm from "@/components/ProjectForm";
import { Button, Card, Empty, ErrorBox, Loading, Modal, PageHeader, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { useLoad } from "@/lib/hooks";
import type { Project } from "@/lib/types";

export default function ProjectsPage() {
  const { data, error, loading, reload } = useLoad(() => api.get<Project[]>("/projects"));
  const [creating, setCreating] = useState(false);
  const toast = useToast();

  return (
    <>
      <PageHeader title="Projects" subtitle="One project per product: details plus photos from different angles." action={<Button onClick={() => setCreating(true)}>+ New project</Button>} />
      <ErrorBox message={error} />
      {loading ? <Loading /> : data && data.length === 0 ? (
        <Empty title="No projects yet">Create one to store a product's photos, title and description.</Empty>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data?.map((p) => (
            <Link key={p.id} href={`/projects/${p.id}`}>
              <Card className="overflow-hidden transition hover:shadow-md">
                <div className="flex h-40 items-center justify-center bg-slate-100">
                  {p.images[0]?.url ? /* eslint-disable-next-line @next/next/no-img-element */ <img src={p.images[0].url} alt={p.name} className="h-full w-full object-cover" /> : <span className="text-sm text-slate-400">No photos yet</span>}
                </div>
                <div className="p-4">
                  <div className="truncate font-semibold text-slate-900">{p.name}</div>
                  <div className="truncate text-sm text-slate-500">{[p.brand, p.category].filter(Boolean).join(" · ") || "-"}</div>
                  <div className="mt-2 text-xs text-slate-500">{p.images.length} photo(s) · {p.video_count} video(s)</div>
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
      {creating && (
        <Modal title="New project" onClose={() => setCreating(false)}>
          <ProjectForm submitLabel="Create project" onSubmit={async (v) => { await api.post("/projects", v); toast("Project created"); setCreating(false); reload(); }} />
        </Modal>
      )}
    </>
  );
}
