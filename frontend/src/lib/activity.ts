import type { Transaction } from "@/lib/api/schemas";

export type Direction = "in" | "out";

export function directionOf(tx: Transaction, accountId: string): Direction {
  return tx.destination_account_id === accountId ? "in" : "out";
}

export function counterpartyOf(tx: Transaction, accountId: string): string {
  return tx.source_account_id === accountId ? tx.destination_account_id : tx.source_account_id;
}

export interface FlowBucket {
  /** ISO date (UTC) of the first day of the bucket. */
  start: string;
  inflow: number;
  outflow: number;
  inCount: number;
  outCount: number;
}

const DAY = 86_400_000;

function utcDay(ts: string): number {
  const d = new Date(ts);
  return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
}

/** Monday of the UTC week containing the day. */
function weekStart(dayMs: number): number {
  const dow = (new Date(dayMs).getUTCDay() + 6) % 7;
  return dayMs - dow * DAY;
}

/**
 * Inflow and outflow per day, or per week when the activity spans more than
 * `maxDailySpanDays`. Periods without activity are included as zeros so the
 * time axis stays honest.
 */
export function bucketFlows(
  transactions: Transaction[],
  accountId: string,
  maxDailySpanDays = 120,
): { bucket: "day" | "week"; points: FlowBucket[] } {
  if (transactions.length === 0) return { bucket: "day", points: [] };
  const days = transactions.map((t) => utcDay(t.timestamp));
  const first = Math.min(...days);
  const last = Math.max(...days);
  const bucket = (last - first) / DAY > maxDailySpanDays ? "week" : "day";
  const key = (ms: number) => (bucket === "week" ? weekStart(ms) : ms);
  const step = bucket === "week" ? 7 * DAY : DAY;

  const map = new Map<number, FlowBucket>();
  for (let t = key(first); t <= key(last); t += step) {
    map.set(t, { start: new Date(t).toISOString(), inflow: 0, outflow: 0, inCount: 0, outCount: 0 });
  }
  for (const tx of transactions) {
    const b = map.get(key(utcDay(tx.timestamp)));
    if (!b) continue;
    if (directionOf(tx, accountId) === "in") {
      b.inflow += tx.amount;
      b.inCount += 1;
    } else {
      b.outflow += tx.amount;
      b.outCount += 1;
    }
  }
  const points = [...map.values()].map((b) => ({ ...b, inflow: round2(b.inflow), outflow: round2(b.outflow) }));
  return { bucket, points };
}

export interface ActivitySummary {
  firstAt: string | null;
  lastAt: string | null;
  inflow: number;
  outflow: number;
  /** Outflow divided by inflow. Null when nothing came in. */
  outInRatio: number | null;
  /** Largest number of transactions on a single UTC day. */
  peakDayCount: number;
  peakDay: string | null;
  activeDays: number;
}

export function summarizeActivity(transactions: Transaction[], accountId: string): ActivitySummary {
  let inflow = 0;
  let outflow = 0;
  const perDay = new Map<number, number>();
  let first: string | null = null;
  let last: string | null = null;
  for (const tx of transactions) {
    if (directionOf(tx, accountId) === "in") inflow += tx.amount;
    else outflow += tx.amount;
    const day = utcDay(tx.timestamp);
    perDay.set(day, (perDay.get(day) ?? 0) + 1);
    if (first === null || tx.timestamp < first) first = tx.timestamp;
    if (last === null || tx.timestamp > last) last = tx.timestamp;
  }
  let peakDay: number | null = null;
  let peakDayCount = 0;
  for (const [day, n] of perDay) {
    if (n > peakDayCount || (n === peakDayCount && peakDay !== null && day < peakDay)) {
      peakDay = day;
      peakDayCount = n;
    }
  }
  return {
    firstAt: first,
    lastAt: last,
    inflow: round2(inflow),
    outflow: round2(outflow),
    outInRatio: inflow > 0 ? outflow / inflow : null,
    peakDayCount,
    peakDay: peakDay === null ? null : new Date(peakDay).toISOString(),
    activeDays: perDay.size,
  };
}

export interface Connection {
  accountId: string;
  /** "both" when money moved in each direction. */
  direction: "sent" | "received" | "both";
  transactionCount: number;
  amountSent: number;
  amountReceived: number;
  firstAt: string;
  lastAt: string;
}

/** Counterparty summary computed from the account's own transactions. */
export function connectionsOf(transactions: Transaction[], accountId: string): Connection[] {
  const map = new Map<string, Connection>();
  for (const tx of transactions) {
    const other = counterpartyOf(tx, accountId);
    const c =
      map.get(other) ??
      ({ accountId: other, direction: "sent", transactionCount: 0, amountSent: 0, amountReceived: 0, firstAt: tx.timestamp, lastAt: tx.timestamp } as Connection);
    c.transactionCount += 1;
    if (directionOf(tx, accountId) === "out") c.amountSent += tx.amount;
    else c.amountReceived += tx.amount;
    if (tx.timestamp < c.firstAt) c.firstAt = tx.timestamp;
    if (tx.timestamp > c.lastAt) c.lastAt = tx.timestamp;
    map.set(other, c);
  }
  return [...map.values()]
    .map((c) => ({
      ...c,
      amountSent: round2(c.amountSent),
      amountReceived: round2(c.amountReceived),
      direction: c.amountSent > 0 && c.amountReceived > 0 ? ("both" as const) : c.amountSent > 0 ? ("sent" as const) : ("received" as const),
    }))
    .sort((a, b) => b.transactionCount - a.transactionCount || a.accountId.localeCompare(b.accountId));
}

const round2 = (n: number) => Math.round(n * 100) / 100;
