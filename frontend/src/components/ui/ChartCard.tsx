"use client";

import { useState, type ReactNode } from "react";
import { Card } from "@/components/ui/Card";
import { Segmented } from "@/components/ui/Form";
import { useI18n } from "@/lib/i18n/useLang";

export interface LegendItem {
  label: string;
  color: string;
}

/**
 * Wrapper every chart sits in: title, legend (identity never relies on color
 * alone), and a toggle to the same numbers as a table.
 */
export function ChartCard({
  title,
  description,
  legend,
  chart,
  table,
  footnote,
}: {
  title: string;
  description?: string;
  legend?: LegendItem[];
  chart: ReactNode;
  table: ReactNode;
  footnote?: ReactNode;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");
  const { t } = useI18n();
  return (
    <Card
      title={title}
      description={description}
      action={
        <Segmented
          label={`${title}: view`}
          value={view}
          onChange={setView}
          options={[
            { value: "chart", label: t.common.chart },
            { value: "table", label: t.common.table },
          ]}
        />
      }
    >
      {legend && legend.length > 1 && (
        <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-2" aria-label={t.common.legend}>
          {legend.map((l) => (
            <li key={l.label} className="flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: l.color }} aria-hidden="true" />
              {l.label}
            </li>
          ))}
        </ul>
      )}
      {view === "chart" ? chart : table}
      {footnote && <p className="mt-3 text-xs text-ink-3">{footnote}</p>}
    </Card>
  );
}
