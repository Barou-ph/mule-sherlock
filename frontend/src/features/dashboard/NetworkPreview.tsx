"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Card } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/States";
import { NetworkCanvas, NetworkLegend } from "@/components/network/NetworkCanvas";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { useI18n } from "@/lib/i18n/useLang";

export function NetworkPreview({ refreshKey = 0 }: { refreshKey?: number }) {
  const router = useRouter();
  const { t } = useI18n();
  const { data, error, reload } = useApi(`network-preview:${refreshKey}`, (signal) =>
    api.networkOverview({ max_nodes: 40, seed_count: 6 }, { signal }),
  );
  return (
    <Card
      title={t.dashboard.netTitle}
      description={t.dashboard.netDesc}
      action={<Link href="/network" className="text-sm text-accent hover:underline">{t.dashboard.netOpen}</Link>}
    >
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={6} label={t.common.loading} />
      ) : data.nodes.length === 0 ? (
        <EmptyState title={t.dashboard.netEmpty} />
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
