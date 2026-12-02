"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorState, LoadingBlock } from "@/components/ui/States";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { DatasetList as DatasetListData } from "@/lib/api/schemas";
import { formatDateTime, formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

export function DatasetList({ data, error, onReload, onChanged }: { data: DatasetListData | null; error: unknown; onReload: () => void; onChanged: () => void }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  async function activate(id: string) {
    setBusy(id);
    setFailure(null);
    try {
      await api.activateDataset(id);
      onChanged();
    } catch (e) {
      setFailure(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card title={t.dataPage.datasetsTitle} description={t.dataPage.datasetsDesc}>
      {error != null ? (
        <ErrorState error={error} onRetry={onReload} />
      ) : !data ? (
        <LoadingBlock label={t.dataPage.loadingDatasets} />
      ) : (
        <ul className="divide-y divide-line">
          {data.items.map((d) => (
            <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 font-medium">
                  {d.name}
                  {d.active && <span className="rounded-full bg-low-soft px-2 py-0.5 text-xs font-semibold text-low">{t.dataPage.activeBadge}</span>}
                </p>
                <p className="text-sm text-ink-2">
                  {t.dataPage.kinds[d.kind] ?? d.kind} · <span className="font-mono text-xs">{d.id}</span>
                  {d.summary && <> · {formatInt(d.summary.accounts_out)} {t.datasetBadge.accounts}, {formatInt(d.summary.transactions_out)} {t.datasetBadge.transactions}</>}
                  {d.created_at && <> · {t.dataPage.added} {formatDateTime(d.created_at)}</>}
                </p>
              </div>
              <Button size="sm" onClick={() => activate(d.id)} disabled={d.active || busy !== null}>{busy === d.id ? t.dataPage.switching : d.active ? t.dataPage.inUse : t.dataPage.useDataset}</Button>
            </li>
          ))}
        </ul>
      )}
      {failure && <p role="alert" className="mt-3 text-sm text-high">{failure}</p>}
    </Card>
  );
}
