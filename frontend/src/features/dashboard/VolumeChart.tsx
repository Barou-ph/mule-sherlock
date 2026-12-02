"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "@/components/ui/ChartCard";
import { ChartTooltipBody } from "@/components/charts/ChartTooltip";
import { Segmented } from "@/components/ui/Form";
import { ErrorState, LoadingBlock } from "@/components/ui/States";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDate, formatInt } from "@/lib/format";
import { useState } from "react";

export function VolumeChart() {
  const [bucket, setBucket] = useState<"day" | "week">("day");
  const { data, error, loading, reload } = useApi(`timeseries:${bucket}`, (signal) => api.timeseries(bucket, { signal }));

  if (error != null) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return <LoadingBlock rows={6} label="Loading transaction volume" />;

  const points = data.points.map((p) => ({
    ...p,
    label: formatDate(p.period).replace(/ \d{4}$/, ""),
  }));
  const legend = [
    { label: "All transactions", color: "var(--series-1)" },
    { label: "Involving a high-risk account", color: "var(--series-2)" },
  ];

  return (
    <div className={loading ? "opacity-60 transition-opacity" : undefined}>
      <ChartCard
        title="Transactions over time"
        description="Completed transactions per period, and how many of them involve an account scored high risk."
        legend={legend}
        footnote="'Involving a high-risk account' counts a transaction when the sender or the receiver is scored HIGH."
        chart={
          <>
            <div className="mb-2"><Segmented label="Time bucket" value={bucket} onChange={setBucket} options={[{ value: "day", label: "Daily" }, { value: "week", label: "Weekly" }]} /></div>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={points} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                  <CartesianGrid vertical={false} stroke="var(--line)" />
                  <XAxis dataKey="label" tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} minTickGap={28} />
                  <YAxis tick={{ fill: "var(--ink-2)", fontSize: 12 }} tickLine={false} axisLine={false} width={44} allowDecimals={false} />
                  <Tooltip
                    content={({ active, payload }) => {
                      if (!active || !payload?.length) return null;
                      const p = payload[0].payload as (typeof points)[number];
                      return (
                        <ChartTooltipBody
                          title={formatDate(p.period)}
                          rows={[
                            { label: "All transactions", value: formatInt(p.transaction_count), color: "var(--series-1)" },
                            { label: "High-risk involved", value: formatInt(p.high_risk_transaction_count), color: "var(--series-2)" },
                            { label: "Amount", value: formatAmount(p.total_amount) },
                          ]}
                        />
                      );
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="transaction_count"
                    stroke="var(--series-1)"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 5, fill: "var(--series-1)", stroke: "var(--surface)", strokeWidth: 2 }}
                    isAnimationActive={true}
                    animationDuration={750}
                    animationEasing="ease-out"
                  />
                  <Line
                    type="monotone"
                    dataKey="high_risk_transaction_count"
                    stroke="var(--series-2)"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 5, fill: "var(--series-2)", stroke: "var(--surface)", strokeWidth: 2 }}
                    isAnimationActive={true}
                    animationDuration={850}
                    animationEasing="ease-out"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </>
        }
        table={
          <div className="max-h-80 overflow-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">Transactions per period</caption>
              <thead className="sticky top-0 bg-surface text-left text-ink-2">
                <tr>
                  <th className="py-1.5 font-medium">Period start</th>
                  <th className="py-1.5 text-right font-medium">Transactions</th>
                  <th className="py-1.5 text-right font-medium">High-risk involved</th>
                  <th className="py-1.5 text-right font-medium">Amount</th>
                </tr>
              </thead>
              <tbody>
                {data.points.map((p) => (
                  <tr key={p.period} className="border-t border-line">
                    <td className="py-1.5">{formatDate(p.period)}</td>
                    <td className="tabular py-1.5 text-right">{formatInt(p.transaction_count)}</td>
                    <td className="tabular py-1.5 text-right">{formatInt(p.high_risk_transaction_count)}</td>
                    <td className="tabular py-1.5 text-right">{formatAmount(p.total_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        }
      />
    </div>
  );
}
