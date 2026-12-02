const intFmt = new Intl.NumberFormat("en-US");
const amountFmt = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const compactFmt = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const dateTimeFmt = new Intl.DateTimeFormat("en-GB", {
  year: "numeric", month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "UTC",
});
const dateFmt = new Intl.DateTimeFormat("en-GB", { year: "numeric", month: "short", day: "2-digit", timeZone: "UTC" });

export const formatInt = (n: number) => intFmt.format(n);
export const formatAmount = (n: number | null | undefined) => (n == null ? "—" : amountFmt.format(n));
export const formatCompact = (n: number) => compactFmt.format(n);

function parse(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** Always UTC, so the same record reads the same for every analyst. */
export function formatDateTime(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? `${dateTimeFmt.format(d)} UTC` : "—";
}

export function formatDate(iso: string | null | undefined): string {
  const d = parse(iso);
  return d ? dateFmt.format(d) : "—";
}

export function formatDuration(seconds: number, lang: "vi" | "en" = "en"): string {
  const u = lang === "vi" ? { d: "ngày", h: "giờ", m: "phút", s: "giây" } : { d: "d", h: "h", m: "min", s: "s" };
  if (seconds < 1) return `0 ${u.s}`;
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  const parts: string[] = [];
  if (d) parts.push(`${d} ${u.d}`);
  if (h) parts.push(`${h} ${u.h}`);
  if (m && !d) parts.push(`${m} ${u.m}`);
  if (s && !d && !h) parts.push(`${s} ${u.s}`);
  return parts.join(" ") || `0 ${u.s}`;
}

/** "2026-01-07" or "2026-01-07T14:00" from a date input → ISO string in UTC, or undefined. */
export function toUtcIso(value: string, endOfDay = false): string | undefined {
  if (!value) return undefined;
  return value.length === 10 ? `${value}T${endOfDay ? "23:59:59" : "00:00:00"}Z` : `${value}:00Z`;
}

const ACRONYMS = new Set(["API", "ATM", "ID"]);

export function titleCase(code: string): string {
  if (ACRONYMS.has(code.toUpperCase())) return code.toUpperCase();
  const text = code.replaceAll("_", " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}
