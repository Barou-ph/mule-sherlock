import { describe, expect, it } from "vitest";
import type { CandidatePath, NetworkEdge, NetworkNode } from "@/lib/api/schemas";
import { edgeKey, missingPathNodes, withPathOverlay } from "@/features/network/pathOverlay";

const node = (id: string): NetworkNode => ({ id, label: id, risk_score: 10, risk_level: "LOW", account_type: "PERSONAL", account_status: "ACTIVE", transaction_count: 1, flags: [], is_focus: false, is_seed: false });
const edge = (s: string, t: string): NetworkEdge => ({ id: `${s}>${t}`, source: s, target: t, amount: 5, transaction_count: 1, first_timestamp: "2026-01-01T00:00:00Z", last_timestamp: "2026-01-01T00:00:00Z" });
const path: CandidatePath = {
  hops: [
    { transaction_id: "t1", source_account_id: "A", destination_account_id: "B", amount: 10, timestamp: "2026-01-01T00:00:00Z" },
    { transaction_id: "t2", source_account_id: "B", destination_account_id: "C", amount: 9, timestamp: "2026-01-01T01:00:00Z" },
  ],
  hop_count: 2, start: "2026-01-01T00:00:00Z", end: "2026-01-01T01:00:00Z", duration_seconds: 3600, first_amount: 10, last_amount: 9, bottleneck_amount: 9,
};

describe("edgeKey", () => {
  it("keeps direction when directed and ignores it otherwise", () => {
    expect(edgeKey("A", "B", true)).toBe("A>B");
    expect(edgeKey("B", "A", true)).toBe("B>A");
    expect(edgeKey("B", "A", false)).toBe(edgeKey("A", "B", false));
  });
});

describe("path overlay", () => {
  it("finds the path accounts missing from the view", () => {
    expect(missingPathNodes(path, [node("A"), node("B")])).toEqual(["C"]);
  });
  it("returns the same arrays when the path is already fully drawn", () => {
    const nodes = [node("A"), node("B"), node("C")];
    const edges = [edge("A", "B"), edge("B", "C")];
    const out = withPathOverlay(nodes, edges, path, [], true);
    expect(out.nodes).toBe(nodes);
    expect(out.edges).toBe(edges);
  });
  it("adds missing hops from the real transactions and missing nodes from lookups", () => {
    const out = withPathOverlay([node("A"), node("B")], [edge("A", "B")], path, [node("C")], true);
    expect(out.nodes.map((n) => n.id)).toEqual(["A", "B", "C"]);
    expect(out.edges.map((e) => e.id)).toEqual(["A>B", "B>C"]);
    expect(out.edges[1]).toMatchObject({ amount: 9, transaction_count: 1, first_timestamp: "2026-01-01T01:00:00Z" });
  });
  it("does nothing without a path", () => {
    const nodes = [node("A")];
    expect(withPathOverlay(nodes, [], null, [], true).nodes).toBe(nodes);
  });
});
