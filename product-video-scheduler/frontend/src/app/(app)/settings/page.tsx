"use client";
import { useEffect, useState } from "react";
import { Button, Card, ErrorBox, Loading, PageHeader, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { YouTubeStatus } from "@/lib/types";

export default function SettingsPage() {
  const yt = useLoad(() => api.get<YouTubeStatus>("/youtube/status"));
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Google redirects back here as /settings?youtube=connected|error&message=...
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const r = q.get("youtube");
    if (!r) return;
    if (r === "connected") toast("YouTube channel connected");
    else setError(q.get("message") || "Could not connect YouTube");
    window.history.replaceState({}, "", "/settings");
    yt.reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function connect() {
    setBusy(true); setError(null);
    try { const { auth_url } = await api.get<{ auth_url: string }>("/youtube/connect"); window.location.href = auth_url; }
    catch (e: any) { setError(e.message); setBusy(false); }
  }
  async function disconnect() {
    if (!confirm("Disconnect this channel? Scheduled posts will fail until you reconnect.")) return;
    setBusy(true);
    try {
      const r = await api.del<{ scheduled_posts_affected: number }>("/youtube/disconnect");
      toast(r.scheduled_posts_affected ? `Disconnected. ${r.scheduled_posts_affected} scheduled post(s) will fail until you reconnect.` : "Disconnected");
      yt.reload();
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  }

  if (yt.loading) return <Loading />;
  const s = yt.data;
  const ch = s?.channel;
  return (
    <>
      <PageHeader title="YouTube connection" subtitle="Authorise this app once through Google. Videos are then published without any manual step." />
      <ErrorBox message={error ?? yt.error} />
      <Card className="mt-4 p-6">
        {ch ? (
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              {ch.thumbnail /* eslint-disable-next-line @next/next/no-img-element */ ? <img src={ch.thumbnail} alt="" className="h-12 w-12 rounded-full" /> : <div className="flex h-12 w-12 items-center justify-center rounded-full bg-red-600 text-white">▶</div>}
              <div>
                <div className="font-semibold text-slate-900">{ch.title}</div>
                <div className="text-sm text-slate-500">Connected {fmtDateTime(ch.connected_at)}</div>
                <span className={`mt-1 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${ch.status === "connected" ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"}`}>{ch.status === "connected" ? "Connected" : "Access expired, reconnect"}</span>
              </div>
            </div>
            <div className="flex gap-2">
              {ch.status !== "connected" && <Button disabled={busy} onClick={connect}>Reconnect</Button>}
              <Button variant="secondary" disabled={busy} onClick={disconnect}>Disconnect</Button>
            </div>
          </div>
        ) : (
          <div className="text-center">
            <p className="mb-4 text-slate-600">No channel connected yet.</p>
            <Button disabled={busy} onClick={connect}>{busy ? "Redirecting…" : "Connect YouTube channel"}</Button>
          </div>
        )}
      </Card>
      <Card className="mt-6 p-6 text-sm text-slate-600">
        <h2 className="mb-2 font-semibold text-slate-900">What this permission allows</h2>
        <ul className="list-disc space-y-1 pl-5">
          <li>Upload videos and set thumbnails on your channel (<code>youtube.upload</code>).</li>
          <li>Read your channel name so we can show which channel is connected (<code>youtube.readonly</code>).</li>
          <li>The app cannot delete videos or read your Google password. Revoke access any time at myaccount.google.com/permissions.</li>
          <li>Your refresh token is stored encrypted on the server.</li>
        </ul>
        {s?.mode === "mock" && <p className="mt-3 rounded bg-amber-50 p-2 text-amber-900">Demo mode is on: clicking Connect creates a fake “Demo Channel” and uploads are simulated.</p>}
      </Card>
    </>
  );
}
