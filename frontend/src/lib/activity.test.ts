import { describe, expect, it } from "vitest";
import { bucketFlows, connectionsOf, counterpartyOf, directionOf, summarizeActivity } from "@/lib/activity";
import type { Transaction } from "@/lib/api/schemas";

const tx = (id: string, ts: string, from: string, to: string, amount: number): Transaction => ({
  transaction_id: id, timestamp: ts, source_account_id: from, destination_account_id: to, amount,
  currency: "USD", transaction_type: "TRANSFER", transaction_channel: null, transaction_status: "COMPLETED",
});

const TXS = [
  tx("t1", "2026-01-01T10:00:00Z", "X", "A", 100),
  tx("t2", "2026-01-01T12:00:00Z", "A", "Y", 95),
  tx("t3", "2026-01-04T09:00:00Z", "X", "A", 50.5),
  tx("t4", "2026-01-04T10:00:00Z", "A", "X", 20.25),
];

describe("direction helpers", () => {
  it("tells received from sent and finds the counterparty", () => {
    expect(directionOf(TXS[0], "A")).toBe("in");
    expect(directionOf(TXS[1], "A")).toBe("out");
    expect(counterpartyOf(TXS[0], "A")).toBe("X");
    expect(counterpartyOf(TXS[1], "A")).toBe("Y");
  });
});

describe("bucketFlows", () => {
  it("returns nothing for no transactions", () => expect(bucketFlows([], "A").points).toEqual([]));

  it("fills days without activity with zeros and sums per day", () => {
    const { bucket, points } = bucketFlows(TXS, "A");
    expect(bucket).toBe("day");
    expect(points.map((p) => p.start.slice(0, 10))).toEqual(["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"]);
    expect(points[0]).toMatchObject({ inflow: 100, outflow: 95, inCount: 1, outCount: 1 });
    expect(points[1]).toMatchObject({ inflow: 0, outflow: 0 });
    expect(points[3]).toMatchObject({ inflow: 50.5, outflow: 20.25 });
  });

  it("conserves totals", () => {
    const { points } = bucketFlows(TXS, "A");
    expect(points.reduce((s, p) => s + p.inflow, 0)).toBeCloseTo(150.5);
    expect(points.reduce((s, p) => s + p.outflow, 0)).toBeCloseTo(115.25);
  });

  it("switches to weekly buckets for long spans, starting on Mondays", () => {
    const long = [tx("a", "2026-01-01T00:00:00Z", "X", "A", 1), tx("b", "2026-08-01T00:00:00Z", "X", "A", 2)];
    const { bucket, points } = bucketFlows(long, "A");
    expect(bucket).toBe("week");
    expect(points.every((p) => new Date(p.start).getUTCDay() === 1)).toBe(true);
    expect(points.reduce((s, p) => s + p.inflow, 0)).toBe(3);
  });
});

describe("summarizeActivity", () => {
  it("computes totals, ratio, range and busiest day", () => {
    const s = summarizeActivity(TXS, "A");
    expect(s).toMatchObject({ inflow: 150.5, outflow: 115.25, activeDays: 2, peakDayCount: 2, firstAt: "2026-01-01T10:00:00Z", lastAt: "2026-01-04T10:00:00Z" });
    expect(s.outInRatio).toBeCloseTo(115.25 / 150.5);
    expect(s.peakDay?.slice(0, 10)).toBe("2026-01-01"); // tie broken by earliest day
  });
  it("has no ratio when nothing was received", () => {
    expect(summarizeActivity([TXS[1]], "A").outInRatio).toBeNull();
  });
});

describe("connectionsOf", () => {
  it("groups by counterparty and classifies flow direction", () => {
    const c = connectionsOf(TXS, "A");
    expect(c.map((x) => x.accountId)).toEqual(["X", "Y"]);
    expect(c[0]).toMatchObject({ direction: "both", transactionCount: 3, amountReceived: 150.5, amountSent: 20.25, firstAt: "2026-01-01T10:00:00Z", lastAt: "2026-01-04T10:00:00Z" });
    expect(c[1]).toMatchObject({ direction: "sent", transactionCount: 1, amountSent: 95 });
  });
});
