"use client";

import { Calendar } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartCard } from "@/components/ui/ChartCard";
import { ChartTooltipBody } from "@/components/charts/ChartTooltip";
import { Segmented } from "@/components/ui/Form";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/States";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDate, formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { useMemo, useState } from "react";

type RangePreset = "7d" | "1m" | "3m" | "all" | "custom";

function shiftIsoDays(isoDate: string, deltaDays: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + deltaDays)).toISOString().slice(0, 10);
}

function clampDate(value: string, min: string, max: string): string {
  if (value < min) return min;
  if (value > max) return max;
  return value;
}

export function VolumeChart({ refreshKey = 0 }: { refreshKey?: number }) {
  const [bucket, setBucket] = useState<"day" | "week">("day");
  const [range, setRange] = useState<RangePreset>("1m");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const { data, error, loading, reload } = useApi(`timeseries:${bucket}:${refreshKey}`, (signal) => api.timeseries(bucket, { signal }));
  const { t } = useI18n();

  const rawPoints = data?.points ?? [];
  const minPeriod = rawPoints[0]?.period ?? "";
  const maxPeriod = rawPoints[rawPoints.length - 1]?.period ?? "";

  const [activeStart, activeEnd] = useMemo(() => {
    if (!minPeriod || !maxPeriod) return ["", ""];
    if (range === "all") return [minPeriod, maxPeriod];
    if (range === "7d") return [clampDate(shiftIsoDays(maxPeriod, -6), minPeriod, maxPeriod), maxPeriod];
    if (range === "1m") return [clampDate(shiftIsoDays(maxPeriod, -29), minPeriod, maxPeriod), maxPeriod];
    if (range === "3m") return [clampDate(shiftIsoDays(maxPeriod, -89), minPeriod, maxPeriod), maxPeriod];
    return [customStart || minPeriod, customEnd || maxPeriod];
  }, [range, minPeriod, maxPeriod, customStart, customEnd]);

  const filtered = useMemo(() => {
    if (!rawPoints.length) return [];
    return rawPoints.filter((p) => (!activeStart || p.period >= activeStart) && (!activeEnd || p.period <= activeEnd));
  }, [rawPoints, activeStart, activeEnd]);

  if (error != null) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return <LoadingBlock rows={6} label={t.common.loading} />;

  const points = filtered.map((p) => ({
    ...p,
    label: formatDate(p.period).replace(/ \d{4}$/, ""),
  }));
  const legend = [
    { label: t.dashboard.volAll, color: "var(--series-1)" },
    { label: t.dashboard.volHigh, color: "var(--series-2)" },
  ];

  function selectPreset(next: "7d" | "1m" | "3m" | "all") {
    setRange(next);
  }

  function handleStartChange(val: string) {
    setRange("custom");
    setCustomStart(val);
    if (!customEnd) setCustomEnd(activeEnd);
  }

  function handleEndChange(val: string) {
    setRange("custom");
    setCustomEnd(val);
    if (!customStart) setCustomStart(activeStart);
  }

  const controls = (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <Segmented
          label={t.dashboard.volBucketLabel}
          value={bucket}
          onChange={setBucket}
          options={[
            { value: "day", label: t.dashboard.volDaily },
            { value: "week", label: t.dashboard.volWeekly },
          ]}
        />
        <div role="group" aria-label={t.dashboard.volRangeLabel} className="inline-flex flex-wrap rounded-md border border-line-strong bg-surface p-0.5">
          {(
            [
              ["7d", t.dashboard.volRange7d],
              ["1m", t.dashboard.volRange1m],
              ["3m", t.dashboard.volRange3m],
              ["all", t.dashboard.volRangeAll],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              aria-pressed={range === key}
              onClick={() => selectPreset(key)}
              className={`h-8 rounded px-2.5 text-sm font-medium transition-colors ${
                range === key ? "bg-accent text-accent-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {minPeriod && maxPeriod && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-ink-2">
          <Calendar size={14} className="text-accent" aria-hidden="true" />
          <label className="inline-flex items-center gap-1.5">
            <span>{t.dashboard.volFromDate}</span>
            <input
              type="date"
              aria-label={t.dashboard.volFromDate}
              value={activeStart}
              min={minPeriod}
              max={activeEnd || maxPeriod}
              onChange={(e) => handleStartChange(e.target.value)}
              className="h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-ink focus:border-accent"
            />
          </label>
          <span aria-hidden="true">–</span>
          <label className="inline-flex items-center gap-1.5">
            <span>{t.dashboard.volToDate}</span>
            <input
              type="date"
              aria-label={t.dashboard.volToDate}
              value={activeEnd}
              min={activeStart || minPeriod}
              max={maxPeriod}
              onChange={(e) => handleEndChange(e.target.value)}
              className="h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-ink focus:border-accent"
            />
          </label>
        </div>
      )}
    </div>
  );

  return (
    <div className={loading ? "opacity-60 transition-opacity" : undefined}>
      <ChartCard
        title={t.dashboard.volTitle}
        description={t.dashboard.volDesc}
        legend={legend}
        footnote={t.dashboard.volFoot}
        chart={
          <>
            {controls}
            {points.length === 0 ? (
              <EmptyState title={t.dashboard.volRangeEmpty} />
            ) : (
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
                              { label: t.dashboard.volAll, value: formatInt(p.transaction_count), color: "var(--series-1)" },
                              { label: t.dashboard.volHigh, value: formatInt(p.high_risk_transaction_count), color: "var(--series-2)" },
                              { label: t.dashboard.volAmount, value: formatAmount(p.total_amount) },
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
            )}
          </>
        }
        table={
          <>
            {controls}
            {filtered.length === 0 ? (
              <EmptyState title={t.dashboard.volRangeEmpty} />
            ) : (
              <div className="max-h-80 overflow-auto">
                <table className="w-full text-sm">
                  <caption className="sr-only">{t.dashboard.volTitle}</caption>
                  <thead className="sticky top-0 bg-surface text-left text-ink-2">
                    <tr>
                      <th className="py-1.5 font-medium">{t.dashboard.volPeriod}</th>
                      <th className="py-1.5 text-right font-medium">{t.dashboard.volTx}</th>
                      <th className="py-1.5 text-right font-medium">{t.dashboard.volHigh}</th>
                      <th className="py-1.5 text-right font-medium">{t.dashboard.volAmount}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((p) => (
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
            )}
          </>
        }
      />
    </div>
  );
}
