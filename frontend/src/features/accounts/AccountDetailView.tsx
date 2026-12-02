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
import { RiskEvidence } from "@/features/accounts/RiskEvidence";
import { CasePicker } from "@/features/investigations/CasePicker";
import { ApiError } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import { connectionsOf, summarizeActivity } from "@/lib/activity";
import { fetchAccountTransactions } from "@/lib/fetchAll";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDate, formatInt, titleCase } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

export function AccountDetailView({ accountId }: { accountId: string }) {
  const { t } = useI18n();
  const account = useApi(`account:${accountId}`, (signal) => api.account(accountId, { signal }));
  const risk = useApi(`risk:${accountId}`, (signal) => api.accountRisk(accountId, { signal }));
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
        <PageHeader title={missing ? t.accountDetail.notFoundTitle : t.accountDetail.titleFallback} back={<Link href="/accounts" className="text-accent hover:underline">{t.accountDetail.back}</Link>} />
        {missing ? (
          <EmptyState title={t.accountDetail.missingTitle(accountId)}>{t.accountDetail.missingBody}</EmptyState>
        ) : (
          <ErrorState error={account.error} onRetry={account.reload} />
        )}
      </>
    );
  }
  if (!account.data) return <LoadingBlock rows={8} label={t.accountDetail.loadingAccount} />;
  const a = account.data;
  const directionKnown = network.data?.directed ?? true;

  return (
    <>
      <PageHeader
        back={<Link href="/accounts" className="text-accent hover:underline">{t.accountDetail.back}</Link>}
        title={<span className="font-mono text-2xl sm:text-3xl">{a.account_id}</span>}
        subtitle={<span className="inline-flex flex-wrap items-center gap-2"><RiskBadge level={a.risk_level} /><span>{t.accountDetail.priorityOf(a.risk_score)}</span></span>}
        actions={
          <>
            <LinkButton href={`/network?focus=${encodeURIComponent(a.account_id)}`} size="sm"><Network size={15} aria-hidden="true" /> {t.accountDetail.openInNetwork}</LinkButton>
            <Popover label={t.accountDetail.addToCase}>
              <CasePicker
                actionLabel={t.accountDetail.addAccount}
                newCaseAccounts={[a.account_id]}
                newCaseTitle={t.accountDetail.reviewPrefix(a.account_id)}
                onAdd={async (caseId) => { await api.addCaseAccount(caseId, a.account_id); }}
              />
            </Popover>
          </>
        }
      />

      <div className="space-y-6">
        <ScoreNotice />
        {!directionKnown && (
          <Notice tone="warning" title={t.accountDetail.unknownDirTitle}>{t.accountDetail.unknownDirBody}</Notice>
        )}

        <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <Card title={t.accountDetail.infoTitle}>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              {[
                [t.accountDetail.infoType, titleCase(a.account_type)],
                [t.accountDetail.infoStatus, titleCase(a.account_status)],
                [t.accountDetail.infoCategory, a.account_category ? titleCase(a.account_category) : "—"],
                [t.accountDetail.infoCountry, a.country_code ?? "—"],
                [t.accountDetail.infoOpened, formatDate(a.account_opened_at)],
                [t.accountDetail.infoSource, a.data_source],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="text-ink-2">{k}</dt>
                  <dd className="break-words font-medium">{v}</dd>
                </div>
              ))}
            </dl>
          </Card>
          {risk.error != null ? (
            <ErrorState error={risk.error} onRetry={risk.reload} />
          ) : risk.data ? (
            <RiskEvidence risk={risk.data} />
          ) : (
            <Card title={t.riskEvidence.title}><LoadingBlock label={t.accountDetail.loadingExplanation} /></Card>
          )}
        </div>

        <section aria-label={t.accountDetail.indicatorsHeading}>
          <h2 className="mb-2 text-lg font-semibold">{t.accountDetail.indicatorsHeading}</h2>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label={t.accountDetail.indTx} value={formatInt(a.transaction_count)} hint={t.accountDetail.indCp(formatInt(a.counterparties))} />
            <Stat label={t.accountDetail.indIn} value={formatAmount(a.total_inflow)} />
            <Stat label={t.accountDetail.indOut} value={formatAmount(a.total_outflow)} />
            <Stat
              label={t.accountDetail.indRatio}
              value={activity?.outInRatio == null ? "—" : `${Math.round(activity.outInRatio * 100)}%`}
              hint={activity?.outInRatio == null ? t.accountDetail.indRatioEmpty : t.accountDetail.indRatioHint}
            />
            <Stat label={t.accountDetail.indFirst} value={activity ? formatDate(activity.firstAt) : "…"} />
            <Stat label={t.accountDetail.indLast} value={activity ? formatDate(activity.lastAt) : "…"} />
            <Stat label={t.accountDetail.indActiveDays} value={activity ? formatInt(activity.activeDays) : "…"} />
            <Stat label={t.accountDetail.indPeakDay} value={activity?.peakDay ? `${activity.peakDayCount} ${t.accountDetail.txUnit}` : "…"} hint={activity?.peakDay ? formatDate(activity.peakDay) : undefined} />
          </dl>
        </section>

        {history.error != null ? (
          <ErrorState error={history.error} onRetry={history.reload} />
        ) : !history.data ? (
          <Card title={t.activityChart.title}><LoadingBlock rows={5} label={t.accountDetail.loadingHistory} /></Card>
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
            <Card title={t.connectedAccounts.title}><LoadingBlock label={t.accountDetail.loadingConnections} /></Card>
          )}
          <Card title={t.accountDetail.localNetTitle} description={t.accountDetail.localNetDesc}>
            {network.error != null ? (
              <ErrorState error={network.error} onRetry={network.reload} />
            ) : !network.data ? (
              <LoadingBlock rows={6} label={t.networkPage.loading} />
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
                {network.data.truncated && <p className="text-xs text-ink-3">{t.accountDetail.localNetTruncated(network.data.nodes.length - 1, formatInt(network.data.total_candidates))}</p>}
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
