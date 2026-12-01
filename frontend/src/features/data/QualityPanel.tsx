"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltipBody } from "@/components/charts/ChartTooltip";
import { Card, Stat } from "@/components/ui/Card";
import { ChartCard } from "@/components/ui/ChartCard";
import { ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import type { ActiveQuality, QualityReport } from "@/lib/api/schemas";
import { formatAmount, formatDate, formatInt, titleCase } from "@/lib/format";

function CountTable({ title, rows, raw = false }: { title: string; rows: Array<[string, number]>; raw?: boolean }) {
  return (
    <div>
      <h4 className="mb-1 text-sm font-semibold">{title}</h4>
      {rows.length === 0 ? <p className="text-sm text-ink-3">None</p> : (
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
              <Bar dataKey="count" fill="var(--series-1)" radius={[4, 4, 0, 0]} maxBarSize={40} isAnimationActive={false} />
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
  const t = q.totals;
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
        <Stat label="Accounts accepted" value={formatInt(t.accounts_valid)} hint={`${formatInt(t.accounts_raw_rows)} rows read, ${formatInt(t.accounts_rejected)} rejected`} />
        <Stat label="Transactions analysed" value={formatInt(t.transactions_valid_included)} hint={`${formatInt(t.transactions_raw_rows)} rows read`} />
        <Stat label="Set aside by status" value={formatInt(t.transactions_excluded_by_status)} hint="Pending, failed or reversed" />
        <Stat label="Transactions rejected" value={formatInt(t.transactions_rejected)} hint="Invalid rows, see issue counts" />
        <Stat label="Accounts without transactions" value={formatInt(q.unique_accounts.accounts_without_transactions)} />
        <Stat label="Time span" value={q.time_coverage.span_days === null ? "—" : `${Math.round(q.time_coverage.span_days)} days`} hint={`${formatDate(q.time_coverage.first_transaction)} to ${formatDate(q.time_coverage.last_transaction)}`} />
        <Stat label="Days with activity" value={formatInt(q.time_coverage.distinct_days_with_activity)} />
        <Stat label="Median amount" value={formatAmount(q.amount_distribution.quantiles.p50 ?? 0)} hint={`95th percentile ${formatAmount(q.amount_distribution.quantiles.p95 ?? 0)}`} />
      </dl>
      <div className="grid gap-4 xl:grid-cols-2">
        <Histogram title="Transaction amounts" description="Transactions per amount range, on a log scale." data={amountBins} xLabel="Amount" seriesLabel="Transactions" unit="Amount range" />
        <Histogram title="Activity per account" description="How many accounts have each number of transactions." data={freqBins} xLabel="Transactions per account" seriesLabel="Accounts" unit="Transactions" />
      </div>
      <Card title="Problems and gaps">
        <div className="grid gap-5 md:grid-cols-3">
          <CountTable title="Validation findings" rows={issues} />
          <CountTable title="Missing values" rows={missing} />
          <CountTable title="Duplicates" rows={[["accounts", q.duplicate_records.accounts], ["transactions, exact", q.duplicate_records.transactions_exact], ["transactions, same id", q.duplicate_records.transactions_id_conflict]].filter(([, v]) => (v as number) > 0) as Array<[string, number]>} />
        </div>
        <div className="mt-5 grid gap-5 md:grid-cols-4">
          {Object.entries(q.categorical_distributions).map(([k, v]) => <CountTable key={k} title={titleCase(k)} raw={k === "currency"} rows={Object.entries(v).sort((a, b) => b[1] - a[1])} />)}
        </div>
      </Card>
    </div>
  );
}

function formatCompactAmount(n: number): string {
  return n >= 1_000_000 ? `${+(n / 1_000_000).toFixed(1)}M` : n >= 1000 ? `${+(n / 1000).toFixed(1)}k` : `${+n.toFixed(n < 10 ? 1 : 0)}`;
}

export function QualityPanel({ data, error, onRetry }: { data: ActiveQuality | null; error: unknown; onRetry: () => void }) {
  if (error != null) return <ErrorState error={error} onRetry={onRetry} />;
  if (!data) return <LoadingBlock rows={6} label="Loading data quality" />;
  return (
    <div className="space-y-4">
      {!data.dataset.direction_known && (
        <Notice tone="warning" title="Transfer direction is not recorded in this dataset">Directional measures and candidate paths are switched off for it.</Notice>
      )}
      {data.dataset.adapter_assumptions.length > 0 && (
        <Notice tone="warning" title="Assumptions made when reading this dataset">
          <ul className="list-disc pl-5">{data.dataset.adapter_assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
        </Notice>
      )}
      <QualityBody q={data} />
    </div>
  );
}
