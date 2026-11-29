"use client";
import { useCallback, useEffect, useRef, useState } from "react";

/** Loads data, and optionally re-loads every `pollMs` (so scheduled -> success changes appear on their own). */
export function useLoad<T>(fn: () => Promise<T>, pollMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const reload = useCallback(async () => {
    try { setData(await fnRef.current()); setError(null); }
    catch (e: any) { setError(e.message || "Failed to load"); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    reload();
    if (!pollMs) return;
    const id = setInterval(() => { if (!document.hidden) reload(); }, pollMs);
    return () => clearInterval(id);
  }, [reload, pollMs]);

  return { data, error, loading, reload };
}
