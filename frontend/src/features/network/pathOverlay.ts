import type { CandidatePath, NetworkEdge, NetworkNode } from "@/lib/api/schemas";

export const edgeKey = (a: string, b: string, directed: boolean) => (directed ? `${a}>${b}` : [a, b].sort().join("~"));

/** Account ids on the path that the current graph view does not contain. */
export function missingPathNodes(path: CandidatePath, nodes: NetworkNode[]): string[] {
  const known = new Set(nodes.map((n) => n.id));
  const ids = [path.hops[0].source_account_id, ...path.hops.map((h) => h.destination_account_id)];
  return [...new Set(ids)].filter((id) => !known.has(id));
}

/**
 * Add the hops of a candidate path that are not already drawn. Every added
 * edge is built from a real transaction returned by the API, never invented.
 */
export function withPathOverlay(
  nodes: NetworkNode[],
  edges: NetworkEdge[],
  path: CandidatePath | null,
  extraNodes: NetworkNode[],
  directed: boolean,
): { nodes: NetworkNode[]; edges: NetworkEdge[] } {
  if (!path) return { nodes, edges };
  const known = new Set(nodes.map((n) => n.id));
  const addNodes = extraNodes.filter((n) => !known.has(n.id));
  const mergedNodes = addNodes.length ? [...nodes, ...addNodes] : nodes;
  const have = new Set(edges.map((e) => edgeKey(e.source, e.target, directed)));
  const addEdges: NetworkEdge[] = [];
  for (const hop of path.hops) {
    const key = edgeKey(hop.source_account_id, hop.destination_account_id, directed);
    if (have.has(key)) continue;
    have.add(key);
    addEdges.push({
      id: key,
      source: hop.source_account_id,
      target: hop.destination_account_id,
      amount: hop.amount,
      transaction_count: 1,
      first_timestamp: hop.timestamp,
      last_timestamp: hop.timestamp,
    });
  }
  return { nodes: mergedNodes, edges: addEdges.length ? [...edges, ...addEdges] : edges };
}
