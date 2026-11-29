export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "-";
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
export function fmtBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 ** 2) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 ** 3) return `${(n / 1024 ** 2).toFixed(1)} MB`;
  return `${(n / 1024 ** 3).toFixed(2)} GB`;
}
/** ISO (UTC) -> value for <input type="datetime-local"> in the browser's local zone */
export function toLocalInput(iso: string | Date): string {
  const d = typeof iso === "string" ? new Date(iso) : iso;
  const p = (x: number) => String(x).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
/** datetime-local value (local time) -> ISO string with UTC offset, which the API requires */
export function localInputToISO(v: string): string { return new Date(v).toISOString(); }
export const tzName = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
export const tagsToString = (t: string[]) => t.join(", ");
export const stringToTags = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
