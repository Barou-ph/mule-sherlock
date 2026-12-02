"use client";

import { Database } from "lucide-react";
import Link from "next/link";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatInt } from "@/lib/format";

export function DatasetBadge() {
  const { data, error, loading } = useApi("health", (signal) => api.health({ signal }));
  return (
    <Link href="/data" className="block rounded-md border border-line bg-surface-2 p-2.5 text-xs hover:border-line-strong">
      <span className="flex items-center gap-1.5 font-medium text-ink">
        <Database size={13} aria-hidden="true" /> Active data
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
