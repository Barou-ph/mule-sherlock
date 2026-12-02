"use client";

import { Database } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

export function DatasetBadge() {
  const { data, error, loading, reload } = useApi("health", (signal) => api.health({ signal }));
  const { t } = useI18n();

  useEffect(() => {
    const onChanged = () => reload();
    window.addEventListener("ms:dataset-changed", onChanged);
    return () => window.removeEventListener("ms:dataset-changed", onChanged);
  }, [reload]);
  return (
    <Link href="/data" className="block rounded-lg border border-line bg-surface-2 p-2.5 text-xs transition-all duration-150 hover:border-accent/40 hover:shadow-xs">
      <span className="flex items-center justify-between gap-1.5 font-medium text-ink">
        <span className="flex items-center gap-1.5">
          <Database size={13} className="text-accent" aria-hidden="true" /> {t.datasetBadge.title}
        </span>
        {data && (
          <span
            className="animate-pulse-dot inline-block h-2 w-2 rounded-full bg-low text-low"
            title={t.datasetBadge.connectedTitle}
            aria-hidden="true"
          />
        )}
        {error != null && (
          <span className="inline-block h-2 w-2 rounded-full bg-high" title={t.datasetBadge.unreachableTitle} aria-hidden="true" />
        )}
      </span>
      {loading && <span className="mt-1 block text-ink-3">{t.datasetBadge.connecting}</span>}
      {error != null && <span className="mt-1 block text-high">{t.datasetBadge.unreachable}</span>}
      {data && (
        <span className="tabular mt-1 block text-ink-2">
          <span className="block break-all font-mono text-[11px]">{data.data_source}</span>
          {formatInt(data.accounts)} {t.datasetBadge.accounts} · {formatInt(data.transactions)} {t.datasetBadge.transactions}
        </span>
      )}
    </Link>
  );
}
