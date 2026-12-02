"use client";

import { useState } from "react";
import { Notice, ErrorState, LoadingBlock, ScoreNotice } from "@/components/ui/States";
import { PageHeader, Stat } from "@/components/ui/Card";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { NetworkPreview } from "@/features/dashboard/NetworkPreview";
import { PatternCounts } from "@/features/dashboard/PatternCounts";
import { RiskHistogram } from "@/features/dashboard/RiskHistogram";
import { StreamPanel } from "@/features/dashboard/StreamPanel";
import { TopAccounts } from "@/features/dashboard/TopAccounts";
import { VolumeChart } from "@/features/dashboard/VolumeChart";

export function DashboardView() {
  const [streamVersion, setStreamVersion] = useState(0);
  const { data, error, reload } = useApi(`summary:${streamVersion}`, (signal) => api.summary({ signal }));
  const { t } = useI18n();

  function handleStreamChanged() {
    setStreamVersion((v) => v + 1);
    window.dispatchEvent(new Event("ms:dataset-changed"));
  }

  return (
    <>
      <PageHeader
        badge={
          <span className="inline-flex items-center gap-2 rounded-full border border-accent/25 bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
            <span className="animate-pulse-dot inline-block h-2 w-2 rounded-full bg-accent" aria-hidden="true" />
            {t.brand.heroBadge}
          </span>
        }
        title={t.dashboard.title}
        subtitle={t.dashboard.subtitle}
      />
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={8} label={t.dashboard.loading} />
      ) : (
        <div className="space-y-6">
          {!data.transaction_direction_known && (
            <Notice tone="warning" title={t.dashboard.unknownDirTitle}>
              {t.dashboard.unknownDirBody}
            </Notice>
          )}
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat className="animate-fade-up stagger-1" label={t.dashboard.statAccounts} value={formatInt(data.total_accounts)} hint={t.dashboard.statSource(data.data_source)} />
            <Stat className="animate-fade-up stagger-2" label={t.dashboard.statTx} value={formatInt(data.total_transactions)} hint={t.dashboard.statTotalAmount(formatAmount(data.total_transaction_amount))} />
            <Stat className="animate-fade-up stagger-3" label={t.dashboard.statHigh} value={formatInt(data.high_risk_accounts)} hint={t.dashboard.statMedLow(formatInt(data.medium_risk_accounts), formatInt(data.low_risk_accounts))} />
            <Stat
              className="animate-fade-up stagger-4"
              label={t.dashboard.statHighShare}
              value={`${data.total_accounts ? ((data.high_risk_accounts / data.total_accounts) * 100).toFixed(1) : "0.0"}%`}
              hint={t.dashboard.statHighHint}
            />
          </dl>
          <ScoreNotice />
          <StreamPanel onChanged={handleStreamChanged} />
          <div className="animate-fade-up stagger-2 grid gap-6 xl:grid-cols-2">
            <RiskHistogram summary={data} />
            <PatternCounts summary={data} />
          </div>
          <div className="animate-fade-up stagger-3">
            <VolumeChart refreshKey={streamVersion} />
          </div>
          <div className="animate-fade-up stagger-4 grid gap-6 2xl:grid-cols-2">
            <TopAccounts refreshKey={streamVersion} />
            <NetworkPreview refreshKey={streamVersion} />
          </div>
        </div>
      )}
    </>
  );
}
