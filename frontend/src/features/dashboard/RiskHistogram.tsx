"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "@/components/ui/ChartCard";
import { ChartTooltipBody } from "@/components/charts/ChartTooltip";
import type { Summary } from "@/lib/api/schemas";
import { formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

export function RiskHistogram({ summary }: { summary: Summary }) {
  const { t } = useI18n();
  const data = summary.risk_score_histogram.map((b) => ({
    range: `${b.lower}–${b.upper === 100 ? 100 : b.upper - 1}`,
    count: b.count,
  }));
  return (
    <ChartCard
      title={t.dashboard.histTitle}
      description={t.dashboard.histDesc}
      footnote={t.dashboard.histFoot}
      chart={
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
              <defs>
                <linearGradient id="momoBarGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.95} />
                  <stop offset="100%" stopColor="var(--accent)" stopOpacity={0.78} />
                </linearGradient>
              </defs>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="range" tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} label={{ value: t.dashboard.histX, position: "insideBottom", offset: -2, fill: "var(--ink-3)", fontSize: 12 }} height={36} />
              <YAxis tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={false} allowDecimals={false} width={40} />
              <Tooltip
                cursor={{ fill: "var(--surface-2)" }}
                content={({ active, payload }) =>
                  active && payload?.length ? (
                    <ChartTooltipBody
                      title={t.dashboard.histTooltip(String(payload[0].payload.range))}
                      rows={[{ label: t.dashboard.histColAccounts, value: formatInt(Number(payload[0].value)), color: "var(--series-1)" }]}
                    />
                  ) : null
                }
              />
              <Bar
                dataKey="count"
                fill="url(#momoBarGrad)"
                radius={[6, 6, 0, 0]}
                maxBarSize={44}
                isAnimationActive={true}
                animationDuration={650}
                animationEasing="ease-out"
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      }
      table={
        <table className="w-full text-sm">
          <caption className="sr-only">{t.dashboard.histTitle}</caption>
          <thead className="text-left text-ink-2">
            <tr><th className="py-1.5 font-medium">{t.dashboard.histColBand}</th><th className="py-1.5 text-right font-medium">{t.dashboard.histColAccounts}</th></tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.range} className="border-t border-line">
                <td className="py-1.5">{d.range}</td>
                <td className="tabular py-1.5 text-right">{formatInt(d.count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      }
    />
  );
}
