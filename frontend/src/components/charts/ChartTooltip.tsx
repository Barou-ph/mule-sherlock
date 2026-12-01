import type { ReactNode } from "react";

export interface TooltipRow {
  label: string;
  value: string;
  color?: string;
}

/** Shared tooltip body for Recharts charts. */
export function ChartTooltipBody({ title, rows }: { title: ReactNode; rows: TooltipRow[] }) {
  return (
    <div className="rounded-md border border-line-strong bg-surface px-3 py-2 text-sm shadow-md">
      <p className="mb-1 font-medium">{title}</p>
      <ul className="space-y-0.5">
        {rows.map((r) => (
          <li key={r.label} className="flex items-center gap-2 text-ink-2">
            {r.color && <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: r.color }} aria-hidden="true" />}
            <span>{r.label}</span>
            <span className="tabular ml-auto pl-3 font-medium text-ink">{r.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
