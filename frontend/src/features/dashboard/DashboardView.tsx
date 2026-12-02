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
      <div className="dashboard-masthead">
        <div className="masthead-eyebrow"><span className="eyebrow-line" /> INTELLIGENCE BRIEFING / 001</div>
        <PageHeader
          title="Investigation dashboard"
          subtitle="Where to look first: which accounts rank highest for review, which patterns drive that ranking, and how activity moves over time."
        />
        <div className="masthead-seal" aria-hidden="true"><span>MS</span><small>CASE<br/>INTEL</small></div>
      </div>
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={8} label="Loading dashboard" />
      ) : (
        <div className="dashboard-content space-y-6">
          {!data.transaction_direction_known && (
            <Notice tone="warning" title="Transfer direction is not known for this dataset">
              The source files do not say who sent and who received. Direction-based measures are not shown and graph edges have no arrows.
            </Notice>
          )}
          <dl className="case-metrics grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Accounts" value={formatInt(data.total_accounts)} hint={`Source: ${data.data_source}`} />
            <Stat label="Transactions" value={formatInt(data.total_transactions)} hint={`Total amount ${formatAmount(data.total_transaction_amount)}`} />
            <Stat label="High review priority" value={formatInt(data.high_risk_accounts)} hint={`${formatInt(data.medium_risk_accounts)} medium · ${formatInt(data.low_risk_accounts)} low`} />
            <Stat
              label="Share of accounts at high priority"
              value={`${data.total_accounts ? ((data.high_risk_accounts / data.total_accounts) * 100).toFixed(1) : "0.0"}%`}
              hint="High priority does not mean guilty"
            />
          </dl>
          <ScoreNotice />
          <div className="dashboard-analysis-grid grid gap-6 xl:grid-cols-2">
            <RiskHistogram summary={data} />
            <PatternCounts summary={data} />
          </div>
          <VolumeChart />
          <div className="grid gap-6 2xl:grid-cols-2">
            <TopAccounts />
            <NetworkPreview />
          </div>
        </div>
      )}
    </>
  );
}
