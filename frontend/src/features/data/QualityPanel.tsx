"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltipBody } from "@/components/charts/ChartTooltip";
import { Card, Stat } from "@/components/ui/Card";
import { ChartCard } from "@/components/ui/ChartCard";
import { ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import type { ActiveQuality, QualityReport } from "@/lib/api/schemas";
import { formatAmount, formatDate, formatInt, titleCase } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

function CountTable({ title, rows, raw = false, noneLabel }: { title: string; rows: Array<[string, number]>; raw?: boolean; noneLabel: string }) {
  return (
    <div>
      <h4 className="mb-1 text-sm font-semibold">{title}</h4>
      {rows.length === 0 ? <p className="text-sm text-ink-3">{noneLabel}</p> : (
        <table className="w-full text-sm">
          <caption className="sr-only">{title}</caption>
          <tbody>{rows.map(([k, v]) => <tr key={k} className="border-t border-line first:border-0"><td className="py-1">{raw ? k : titleCase(k)}</td><td className="tabular py-1 text-right">{formatInt(v)}</td></tr>)}</tbody>
        </table>
      )}
    </div>
  );
}

function Histogram({ title, description, data, xLabel, seriesLabel, unit }: { title: string; description: string; data: Array<{ range: string; count: number }>; xLabel: string; seriesLabel: string; unit: string }) {
  return (
    <ChartCard
      title={title}
      description={description}
      chart={
        <div className="h-60 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="range" tick={{ fill: "var(--ink-2)", fontSize: 11 }} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} interval="preserveStartEnd" label={{ value: xLabel, position: "insideBottom", offset: -2, fill: "var(--ink-3)", fontSize: 12 }} height={38} />
              <YAxis tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={false} width={44} allowDecimals={false} />
              <Tooltip cursor={{ fill: "var(--surface-2)" }} content={({ active, payload }) => active && payload?.length ? <ChartTooltipBody title={`${payload[0].payload.range}`} rows={[{ label: seriesLabel, value: formatInt(Number(payload[0].value)), color: "var(--series-1)" }]} /> : null} />
              <Bar dataKey="count" fill="var(--series-1)" radius={[4, 4, 0, 0]} maxBarSize={40} isAnimationActive={true} animationDuration={600} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      }
      table={
        <table className="w-full text-sm">
          <caption className="sr-only">{title}</caption>
          <thead className="text-left text-ink-2"><tr><th className="py-1.5 font-medium">{unit}</th><th className="py-1.5 text-right font-medium">{seriesLabel}</th></tr></thead>
          <tbody>{data.map((d) => <tr key={d.range} className="border-t border-line"><td className="py-1.5">{d.range}</td><td className="tabular py-1.5 text-right">{formatInt(d.count)}</td></tr>)}</tbody>
        </table>
      }
    />
  );
}

export function QualityBody({ q }: { q: QualityReport }) {
  const { t } = useI18n();
  const tot = q.totals;
  const issues = [
    ...Object.entries(q.issue_counts.accounts).map(([k, v]) => [`accounts: ${k}`, v] as [string, number]),
    ...Object.entries(q.issue_counts.transactions).map(([k, v]) => [`transactions: ${k}`, v] as [string, number]),
  ];
  const missing = [
    ...Object.entries(q.missing_values.accounts).filter(([, v]) => v > 0).map(([k, v]) => [`accounts.${k}`, v] as [string, number]),
    ...Object.entries(q.missing_values.transactions).filter(([, v]) => v > 0).map(([k, v]) => [`transactions.${k}`, v] as [string, number]),
  ];
  const amountBins = q.amount_distribution.log10_histogram.map((b) => ({
    range: `${formatCompactAmount(b.lower)}–${formatCompactAmount(b.upper)}`,
    count: b.count,
  }));
  const freqBins = q.transaction_frequency.per_account_histogram.map((b) => ({ range: b.bucket, count: b.accounts }));

  return (
    <div className="space-y-4">
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t.quality.statAccValid} value={formatInt(tot.accounts_valid)} hint={t.quality.statAccHint(formatInt(tot.accounts_raw_rows), formatInt(tot.accounts_rejected))} />
        <Stat label={t.quality.statTxValid} value={formatInt(tot.transactions_valid_included)} hint={t.quality.statTxHint(formatInt(tot.transactions_raw_rows))} />
        <Stat label={t.quality.statTxExcl} value={formatInt(tot.transactions_excluded_by_status)} hint={t.quality.statTxExclHint} />
        <Stat label={t.quality.statTxRej} value={formatInt(tot.transactions_rejected)} hint={t.quality.statTxRejHint} />
        <Stat label={t.quality.statAccNoTx} value={formatInt(q.unique_accounts.accounts_without_transactions)} />
        <Stat label={t.quality.statSpan} value={q.time_coverage.span_days === null ? "—" : `${Math.round(q.time_coverage.span_days)} ${t.common.days}`} hint={t.quality.statSpanTo(formatDate(q.time_coverage.first_transaction), formatDate(q.time_coverage.last_transaction))} />
        <Stat label={t.quality.statActiveDays} value={formatInt(q.time_coverage.distinct_days_with_activity)} />
        <Stat label={t.quality.statMedian} value={formatAmount(q.amount_distribution.quantiles.p50 ?? 0)} hint={t.quality.statP95(formatAmount(q.amount_distribution.quantiles.p95 ?? 0))} />
      </dl>
      <div className="grid gap-4 xl:grid-cols-2">
        <Histogram title={t.quality.histAmtTitle} description={t.quality.histAmtDesc} data={amountBins} xLabel={t.quality.histAmtX} seriesLabel={t.dashboard.statTx} unit={t.quality.histAmtUnit} />
        <Histogram title={t.quality.histFreqTitle} description={t.quality.histFreqDesc} data={freqBins} xLabel={t.quality.histFreqX} seriesLabel={t.dashboard.statAccounts} unit={t.quality.histFreqUnit} />
      </div>
      <Card title={t.quality.problemsTitle}>
        <div className="grid gap-5 md:grid-cols-3">
          <CountTable title={t.quality.valFindings} rows={issues} noneLabel={t.common.none} />
          <CountTable title={t.quality.missingValues} rows={missing} noneLabel={t.common.none} />
          <CountTable title={t.quality.duplicates} rows={[[t.quality.dupAccounts, q.duplicate_records.accounts], [t.quality.dupTxExact, q.duplicate_records.transactions_exact], [t.quality.dupTxConflict, q.duplicate_records.transactions_id_conflict]].filter(([, v]) => (v as number) > 0) as Array<[string, number]>} noneLabel={t.common.none} />
        </div>
        <div className="mt-5 grid gap-5 md:grid-cols-4">
          {Object.entries(q.categorical_distributions).map(([k, v]) => <CountTable key={k} title={titleCase(k)} raw={k === "currency"} rows={Object.entries(v).sort((a, b) => b[1] - a[1])} noneLabel={t.common.none} />)}
        </div>
      </Card>
    </div>
  );
}

function formatCompactAmount(n: number): string {
  return n >= 1_000_000 ? `${+(n / 1_000_000).toFixed(1)}M` : n >= 1000 ? `${+(n / 1000).toFixed(1)}k` : `${+n.toFixed(n < 10 ? 1 : 0)}`;
}

export function QualityPanel({ data, error, onRetry }: { data: ActiveQuality | null; error: unknown; onRetry: () => void }) {
  const { t } = useI18n();
  if (error != null) return <ErrorState error={error} onRetry={onRetry} />;
  if (!data) return <LoadingBlock rows={6} label={t.quality.loading} />;

  const assumptions = data.dataset.adapter_assumptions.filter(
    (assumption) =>
      assumption !== "account_type defaulted to PERSONAL and account_status to ACTIVE (not provided by AMLSim)." &&
      assumption !== "currency defaulted to USD; status defaulted to COMPLETED.",
  );

  return (
    <div className="space-y-4">
      {!data.dataset.direction_known && (
        <Notice tone="warning" title={t.quality.unknownDirTitle}>{t.quality.unknownDirBody}</Notice>
      )}
      {assumptions.length > 0 && (
        <Notice tone="warning" title={t.quality.assumptionsTitle}>
          <ul className="list-disc pl-5">{assumptions.map((assumption) => <li key={assumption}>{assumption}</li>)}</ul>
        </Notice>
      )}
      <QualityBody q={data} />
    </div>
  );
}
