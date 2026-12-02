"use client";

import { Notice, ErrorState, LoadingBlock, ScoreNotice } from "@/components/ui/States";
import { PageHeader, Stat } from "@/components/ui/Card";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatInt } from "@/lib/format";
import { NetworkPreview } from "@/features/dashboard/NetworkPreview";
import { PatternCounts } from "@/features/dashboard/PatternCounts";
import { RiskHistogram } from "@/features/dashboard/RiskHistogram";
import { TopAccounts } from "@/features/dashboard/TopAccounts";
import { VolumeChart } from "@/features/dashboard/VolumeChart";

export function DashboardView() {
  const { data, error, reload } = useApi("summary", (signal) => api.summary({ signal }));

  return (
    <>
      <PageHeader
        badge={
          <span className="inline-flex items-center gap-2 rounded-full border border-accent/25 bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
            <span className="animate-pulse-dot inline-block h-2 w-2 rounded-full bg-accent" aria-hidden="true" />
            MoMo Anti-Fraud &amp; Risk Intelligence
          </span>
        }
        title="Investigation dashboard"
        subtitle="Where to look first: which accounts rank highest for review, which patterns drive that ranking, and how activity moves over time."
      />
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={8} label="Loading dashboard" />
      ) : (
        <div className="space-y-6">
          {!data.transaction_direction_known && (
            <Notice tone="warning" title="Transfer direction is not known for this dataset">
              The source files do not say who sent and who received. Direction-based measures are not shown and graph edges have no arrows.
            </Notice>
          )}
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat className="animate-fade-up stagger-1" label="Accounts" value={formatInt(data.total_accounts)} hint={`Source: ${data.data_source}`} />
            <Stat className="animate-fade-up stagger-2" label="Transactions" value={formatInt(data.total_transactions)} hint={`Total amount ${formatAmount(data.total_transaction_amount)}`} />
            <Stat className="animate-fade-up stagger-3" label="High review priority" value={formatInt(data.high_risk_accounts)} hint={`${formatInt(data.medium_risk_accounts)} medium · ${formatInt(data.low_risk_accounts)} low`} />
            <Stat
              className="animate-fade-up stagger-4"
              label="Share of accounts at high priority"
              value={`${data.total_accounts ? ((data.high_risk_accounts / data.total_accounts) * 100).toFixed(1) : "0.0"}%`}
              hint="High priority does not mean guilty"
            />
          </dl>
          <ScoreNotice />
          <div className="animate-fade-up stagger-2 grid gap-6 xl:grid-cols-2">
            <RiskHistogram summary={data} />
            <PatternCounts summary={data} />
          </div>
          <div className="animate-fade-up stagger-3">
            <VolumeChart />
          </div>
          <div className="animate-fade-up stagger-4 grid gap-6 2xl:grid-cols-2">
            <TopAccounts />
            <NetworkPreview />
          </div>
        </div>
      )}
    </>
  );
}
