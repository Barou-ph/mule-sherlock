"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Card } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/States";
import { NetworkCanvas, NetworkLegend } from "@/components/network/NetworkCanvas";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";

export function NetworkPreview() {
  const router = useRouter();
  const { data, error, reload } = useApi("network-preview", (signal) =>
    api.networkOverview({ max_nodes: 40, seed_count: 6 }, { signal }),
  );
  return (
    <Card
      title="Network overview"
      description="Highest-scored accounts and their busiest counterparties. Select an account to open its file."
      action={<Link href="/network" className="text-sm text-accent hover:underline">Open explorer</Link>}
    >
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={6} label="Loading network" />
      ) : data.nodes.length === 0 ? (
        <EmptyState title="No transactions to draw" />
      ) : (
        <div className="space-y-3">
          <NetworkCanvas
            nodes={data.nodes}
            edges={data.edges}
            directed={data.directed}
            height={360}
            compact
            onSelectNode={(id) => id && router.push(`/accounts/${encodeURIComponent(id)}`)}
          />
          <NetworkLegend directed={data.directed} />
        </div>
      )}
    </Card>
  );
}
