"use client";

import { Database } from "lucide-react";
import Link from "next/link";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatInt } from "@/lib/format";

export function DatasetBadge() {
  const { data, error, loading } = useApi("health", (signal) => api.health({ signal }));
  return (
    <Link href="/data" className="block rounded-lg border border-line bg-surface-2 p-2.5 text-xs transition-all duration-150 hover:border-accent/40 hover:shadow-xs">
      <span className="flex items-center justify-between gap-1.5 font-medium text-ink">
        <span className="flex items-center gap-1.5">
          <Database size={13} className="text-accent" aria-hidden="true" /> Active data
        </span>
        {data && (
          <span
            className="animate-pulse-dot inline-block h-2 w-2 rounded-full bg-low text-low"
            title="API connected"
            aria-hidden="true"
          />
        )}
        {error != null && (
          <span className="inline-block h-2 w-2 rounded-full bg-high" title="API unreachable" aria-hidden="true" />
        )}
      </span>
      {loading && <span className="mt-1 block text-ink-3">Connecting…</span>}
      {error != null && <span className="mt-1 block text-high">API not reachable</span>}
      {data && (
        <span className="tabular mt-1 block text-ink-2">
          <span className="block break-all font-mono text-[11px]">{data.data_source}</span>
          {formatInt(data.accounts)} accounts · {formatInt(data.transactions)} transactions
        </span>
      )}
    </Link>
  );
}
