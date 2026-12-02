"use client";

import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/Button";
import { cn } from "@/components/ui/cn";
import { useI18n } from "@/lib/i18n/useLang";

export interface Column<T> {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
  align?: "left" | "right";
  /** Server-side sort key; omit for non-sortable columns. */
  sortKey?: string;
  className?: string;
}

export interface SortState {
  key: string;
  order: "asc" | "desc";
}

export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  sort,
  onSort,
  busy,
  onRowClick,
  selectedKey,
}: {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  sort?: SortState;
  onSort?: (key: string) => void;
  busy?: boolean;
  onRowClick?: (row: T) => void;
  selectedKey?: string | null;
}) {
  return (
    <div className={cn("overflow-x-auto rounded-xl border border-line bg-surface", busy && "opacity-60 transition-opacity")} aria-busy={busy}>
      <table className="w-full min-w-max border-collapse text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-surface-2 text-ink-2">
          <tr>
            {columns.map((c) => {
              const active = sort && c.sortKey === sort.key;
              return (
                <th
                  key={c.key}
                  scope="col"
                  aria-sort={active ? (sort!.order === "asc" ? "ascending" : "descending") : undefined}
                  className={cn("whitespace-nowrap px-3 py-2.5 font-medium", c.align === "right" ? "text-right" : "text-left", c.className)}
                >
                  {c.sortKey && onSort ? (
                    <button
                      type="button"
                      onClick={() => onSort(c.sortKey!)}
                      className={cn("inline-flex items-center gap-1 transition-colors hover:text-ink", active && "text-accent")}
                    >
                      {c.header}
                      {active && (sort!.order === "asc" ? <ArrowUp size={13} aria-hidden="true" /> : <ArrowDown size={13} aria-hidden="true" />)}
                    </button>
                  ) : (
                    c.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const key = rowKey(row);
            return (
              <tr
                key={key}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                aria-selected={selectedKey === undefined ? undefined : selectedKey === key}
                className={cn(
                  "border-t border-line transition-colors duration-150 hover:bg-surface-2",
                  onRowClick && "cursor-pointer",
                  selectedKey === key && "bg-accent-soft hover:bg-accent-soft",
                )}
              >
                {columns.map((c) => (
                  <td key={c.key} className={cn("px-3 py-2 align-middle", c.align === "right" && "text-right tabular", c.className)}>
                    {c.cell(row)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onPage,
  noun = "results",
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
  noun?: string;
}) {
  const { t } = useI18n();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  const localizedNoun = t.common.nouns[noun as keyof typeof t.common.nouns] ?? noun;
  return (
    <nav aria-label="Pagination" className="mt-3 flex flex-wrap items-center justify-between gap-3 text-sm text-ink-2">
      <p className="tabular">
        {t.common.rangeOf(from.toLocaleString("en-US"), to.toLocaleString("en-US"), total.toLocaleString("en-US"), localizedNoun)}
      </p>
      <div className="flex items-center gap-2">
        <Button size="sm" onClick={() => onPage(page - 1)} disabled={page <= 1} aria-label={t.common.previous}>
          <ChevronLeft size={14} aria-hidden="true" /> {t.common.previous}
        </Button>
        <span className="tabular px-1">
          {t.common.pageOf(page, pages)}
        </span>
        <Button size="sm" onClick={() => onPage(page + 1)} disabled={page >= pages} aria-label={t.common.next}>
          {t.common.next} <ChevronRight size={14} aria-hidden="true" />
        </Button>
      </div>
    </nav>
  );
}
