"use client";

import { Network } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { LinkButton } from "@/components/ui/Button";
import { Card, PageHeader, Stat } from "@/components/ui/Card";
import { NetworkCanvas, NetworkLegend } from "@/components/network/NetworkCanvas";
import { Popover } from "@/components/ui/Popover";
import { RiskBadge } from "@/components/ui/Risk";
import { EmptyState, ErrorState, LoadingBlock, Notice, ScoreNotice } from "@/components/ui/States";
import { ActivityChart } from "@/features/accounts/ActivityChart";
import { AICopilot } from "@/features/accounts/AICopilot";
import { AccountTransactions } from "@/features/accounts/AccountTransactions";
import { ConnectedAccounts } from "@/features/accounts/ConnectedAccounts";
import { RiskExplanation } from "@/features/accounts/RiskExplanation";
import { CasePicker } from "@/features/investigations/CasePicker";
import { ApiError } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import { connectionsOf, summarizeActivity } from "@/lib/activity";
import { fetchAccountTransactions } from "@/lib/fetchAll";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDate, formatInt, titleCase } from "@/lib/format";

export function AccountDetailView({ accountId }: { accountId: string }) {
  const account = useApi(`account:${accountId}`, (signal) => api.account(accountId, { signal }));
  const report = useApi(`report:${accountId}`, (signal) => api.accountReport(accountId, { signal }));
  const history = useApi(`history:${accountId}`, (signal) => fetchAccountTransactions(accountId, signal));
  const network = useApi(`ego:${accountId}`, (signal) => api.accountNetwork(accountId, { max_nodes: 40 }, { signal }));
  const [counterparty, setCounterparty] = useState<string | null>(null);

  const nodeMap = useMemo(() => new Map((network.data?.nodes ?? []).map((n) => [n.id, n])), [network.data]);
  const activity = useMemo(() => (history.data ? summarizeActivity(history.data.items, accountId) : null), [history.data, accountId]);
  const connections = useMemo(() => (history.data ? connectionsOf(history.data.items, accountId) : []), [history.data, accountId]);

  if (account.error != null) {
    const missing = account.error instanceof ApiError && account.error.status === 404;
    return (
      <>
        <PageHeader title={missing ? "Account not found" : "Account"} back={<Link href="/accounts" className="text-accent hover:underline">All accounts</Link>} />
        {missing ? (
          <EmptyState title={`No account ${accountId} in the active dataset`}>It may belong to a different dataset. Check the active dataset on the Data page.</EmptyState>
        ) : (
          <ErrorState error={account.error} onRetry={account.reload} />
        )}
      </>
    );
  }
  if (!account.data) return <LoadingBlock rows={8} label="Loading account" />;
  const a = account.data;
  const directionKnown = network.data?.directed ?? true;

  return (
    <>
      <PageHeader
        back={<Link href="/accounts" className="text-accent hover:underline">All accounts</Link>}
        title={<span className="font-mono text-2xl sm:text-3xl">{a.account_id}</span>}
        subtitle={<span className="inline-flex flex-wrap items-center gap-2"><RiskBadge level={a.risk_level} /><span>Review priority {a.risk_score} of 100</span></span>}
        actions={
          <>
            <LinkButton href={`/network?focus=${encodeURIComponent(a.account_id)}`} size="sm"><Network size={15} aria-hidden="true" /> Open in network explorer</LinkButton>
            <Popover label="Add to case">
              <CasePicker
                actionLabel="Add account"
                newCaseAccounts={[a.account_id]}
                newCaseTitle={`Review ${a.account_id}`}
                onAdd={async (caseId) => { await api.addCaseAccount(caseId, a.account_id); }}
              />
            </Popover>
          </>
        }
      />

      <div className="space-y-6">
        <ScoreNotice />
        {!directionKnown && (
          <Notice tone="warning" title="Direction is unknown in this dataset">Sent and received cannot be told apart, so flow direction is shown as recorded and may not be reliable.</Notice>
        )}

        <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <Card title="Account information">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              {[
                ["Type", titleCase(a.account_type)],
                ["Status", titleCase(a.account_status)],
                ["Category", a.account_category ? titleCase(a.account_category) : "—"],
                ["Country", a.country_code ?? "—"],
                ["Opened", formatDate(a.account_opened_at)],
                ["Data source", a.data_source],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="text-ink-2">{k}</dt>
                  <dd className="break-words font-medium">{v}</dd>
                </div>
              ))}
            </dl>
          </Card>
          {report.error != null ? (
            <ErrorState error={report.error} onRetry={report.reload} />
          ) : report.data ? (
            <RiskExplanation report={report.data} />
          ) : (
            <Card title="Why this account was scored"><LoadingBlock label="Loading explanation" /></Card>
          )}
        </div>

        <section aria-label="Indicators">
          <h2 className="mb-2 text-lg font-semibold">Indicators from transaction history</h2>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Transactions" value={formatInt(a.transaction_count)} hint={`${formatInt(a.counterparties)} counterparties`} />
            <Stat label="Received" value={formatAmount(a.total_inflow)} />
            <Stat label="Sent" value={formatAmount(a.total_outflow)} />
            <Stat
              label="Sent as share of received"
              value={activity?.outInRatio == null ? "—" : `${Math.round(activity.outInRatio * 100)}%`}
              hint={activity?.outInRatio == null ? "Nothing received" : "A value near 100% means money leaves about as fast as it arrives"}
            />
            <Stat label="First activity" value={activity ? formatDate(activity.firstAt) : "…"} />
            <Stat label="Last activity" value={activity ? formatDate(activity.lastAt) : "…"} />
            <Stat label="Active days" value={activity ? formatInt(activity.activeDays) : "…"} />
            <Stat label="Busiest day" value={activity?.peakDay ? `${activity.peakDayCount} tx` : "…"} hint={activity?.peakDay ? formatDate(activity.peakDay) : undefined} />
          </dl>
        </section>

        {history.error != null ? (
          <ErrorState error={history.error} onRetry={history.reload} />
        ) : !history.data ? (
          <Card title="Activity timeline"><LoadingBlock rows={5} label="Loading history" /></Card>
        ) : (
          <ActivityChart accountId={accountId} transactions={history.data.items} capped={history.data.capped} total={history.data.total} />
        )}

        <div className="grid gap-6 2xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          {history.data ? (
            <ConnectedAccounts
              connections={connections}
              nodes={nodeMap}
              directionKnown={directionKnown}
              onShowTransactions={(id) => {
                setCounterparty(id);
                document.getElementById("account-transactions")?.scrollIntoView({ behavior: "smooth" });
              }}
            />
          ) : (
            <Card title="Connected accounts"><LoadingBlock label="Loading connections" /></Card>
          )}
          <Card title="Local network" description="This account and its busiest counterparties. Select one to see only the transactions with it.">
            {network.error != null ? (
              <ErrorState error={network.error} onRetry={network.reload} />
            ) : !network.data ? (
              <LoadingBlock rows={6} label="Loading network" />
            ) : (
              <div className="space-y-3">
                <NetworkCanvas
                  nodes={network.data.nodes}
                  edges={network.data.edges}
                  directed={network.data.directed}
                  height={340}
                  compact
                  selectedNodeId={counterparty}
                  onSelectNode={(id) => setCounterparty(id && id !== accountId ? id : null)}
                />
                <NetworkLegend directed={network.data.directed} />
                {network.data.truncated && <p className="text-xs text-ink-3">Showing the {network.data.nodes.length - 1} most active of {formatInt(network.data.total_candidates)} counterparties.</p>}
              </div>
            )}
          </Card>
        </div>

        <AICopilot accountId={accountId} />

        <div id="account-transactions" className="scroll-mt-4">
          <AccountTransactions accountId={accountId} counterparty={counterparty} onCounterparty={setCounterparty} />
        </div>
      </div>
    </>
  );
}
