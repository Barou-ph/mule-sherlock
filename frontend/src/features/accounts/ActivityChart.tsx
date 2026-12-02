"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltipBody } from "@/components/charts/ChartTooltip";
import { ChartCard } from "@/components/ui/ChartCard";
import { EmptyState } from "@/components/ui/States";
import type { Transaction } from "@/lib/api/schemas";
import { bucketFlows } from "@/lib/activity";
import { formatAmount, formatCompact, formatDate, formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

export function ActivityChart({ accountId, transactions, capped, total }: { accountId: string; transactions: Transaction[]; capped: boolean; total: number }) {
  const { t } = useI18n();
  const { bucket, points } = bucketFlows(transactions, accountId);
  if (points.length === 0) {
    return <EmptyState title={t.activityChart.emptyTitle}>{t.activityChart.emptyBody}</EmptyState>;
  }
  const data = points.map((p) => ({ ...p, label: formatDate(p.start).replace(/ \d{4}$/, "") }));
  return (
    <ChartCard
      title={t.activityChart.title}
      description={bucket === "week" ? t.activityChart.descWeek : t.activityChart.descDay}
      legend={[
        { label: t.activityChart.received, color: "var(--series-1)" },
        { label: t.activityChart.sent, color: "var(--series-2)" },
      ]}
      footnote={capped ? t.activityChart.cappedFoot(formatInt(transactions.length), formatInt(total)) : undefined}
      chart={
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }} barGap={2}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="label" tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} minTickGap={28} />
              <YAxis tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={false} width={48} tickFormatter={(v: number) => formatCompact(v)} />
              <Tooltip
                cursor={{ fill: "var(--surface-2)" }}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const p = payload[0].payload as (typeof data)[number];
                  return (
                    <ChartTooltipBody
                      title={bucket === "week" ? t.activityChart.weekOf(formatDate(p.start)) : formatDate(p.start)}
                      rows={[
                        { label: `${t.activityChart.received} (${p.inCount})`, value: formatAmount(p.inflow), color: "var(--series-1)" },
                        { label: `${t.activityChart.sent} (${p.outCount})`, value: formatAmount(p.outflow), color: "var(--series-2)" },
                      ]}
                    />
                  );
                }}
              />
              <Bar dataKey="inflow" fill="var(--series-1)" radius={[3, 3, 0, 0]} maxBarSize={16} isAnimationActive={true} animationDuration={600} />
              <Bar dataKey="outflow" fill="var(--series-2)" radius={[3, 3, 0, 0]} maxBarSize={16} isAnimationActive={true} animationDuration={650} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      }
      table={
        <div className="max-h-80 overflow-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">{t.activityChart.title}</caption>
            <thead className="sticky top-0 bg-surface text-left text-ink-2">
              <tr>
                <th className="py-1.5 font-medium">{t.activityChart.periodStart}</th>
                <th className="py-1.5 text-right font-medium">{t.activityChart.received}</th>
                <th className="py-1.5 text-right font-medium">{t.activityChart.sent}</th>
              </tr>
            </thead>
            <tbody>
              {points.filter((p) => p.inCount + p.outCount > 0).map((p) => (
                <tr key={p.start} className="border-t border-line">
                  <td className="py-1.5">{formatDate(p.start)}</td>
                  <td className="tabular py-1.5 text-right">{formatAmount(p.inflow)} ({p.inCount})</td>
                  <td className="tabular py-1.5 text-right">{formatAmount(p.outflow)} ({p.outCount})</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      }
    />
  );
}
