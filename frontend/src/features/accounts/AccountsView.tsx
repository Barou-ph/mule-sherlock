"use client";

import { FolderPlus } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Field, Select, TextInput } from "@/components/ui/Form";
import { RiskBadge, RiskScore } from "@/components/ui/Risk";
import { EmptyState, ErrorState, LoadingBlock, ScoreNotice } from "@/components/ui/States";
import { DataTable, Pagination, type Column } from "@/components/ui/Table";
import { AccountLink } from "@/features/accounts/AccountLink";
import { CreateCaseForm } from "@/features/investigations/CreateCaseForm";
import { api } from "@/lib/api/endpoints";
import type { Account, RiskLevel } from "@/lib/api/schemas";
import { useApi } from "@/lib/hooks/useApi";
import { useUrlState } from "@/lib/hooks/useUrlState";
import { formatAmount, formatInt, titleCase } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { flagLabel } from "@/lib/labels";

const PAGE_SIZE = 25;
const SORT_KEYS = ["risk_score", "ml_score", "transaction_count", "counterparties", "total_inflow", "total_outflow", "account_id"];

export function AccountsView() {
  const { lang, t } = useI18n();
  const url = useUrlState();
  const search = url.get("search");
  const level = url.get("risk_level") as RiskLevel | "";
  const flag = url.get("flag");
  const sort = SORT_KEYS.includes(url.get("sort")) ? url.get("sort") : "risk_score";
  const order = url.get("order") === "asc" ? "asc" : "desc";
  const page = Math.max(1, Number.parseInt(url.get("page", "1"), 10) || 1);

  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [creating, setCreating] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const summary = useApi("summary", (signal) => api.summary({ signal }));
  const key = JSON.stringify({ search, level, flag, sort, order, page });
  const { data, error, loading, reload } = useApi(`accounts:${key}`, (signal) =>
    api.accounts({ search, risk_level: level, flag, sort, order, page, page_size: PAGE_SIZE }, { signal }),
  );

  const flagOptions = Object.keys(summary.data?.flag_counts ?? {}).sort();

  function toggle(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function onSort(sortKey: string) {
    url.set({ sort: sortKey, order: sort === sortKey && order === "desc" ? "asc" : "desc" });
  }

  const columns: Column<Account>[] = [
    {
      key: "select",
      header: t.accounts.colSelect,
      cell: (a) => (
        <input
          type="checkbox"
          className="h-4 w-4 accent-[var(--accent)]"
          checked={selected.has(a.account_id)}
          onChange={() => toggle(a.account_id)}
          onClick={(e) => e.stopPropagation()}
          aria-label={t.accounts.selectAria(a.account_id)}
        />
      ),
    },
    { key: "id", header: t.accounts.colAccount, sortKey: "account_id", cell: (a) => <AccountLink id={a.account_id} /> },
    { key: "score", header: t.accounts.colScore, sortKey: "risk_score", cell: (a) => <RiskScore score={a.risk_score} level={a.risk_level} /> },
    { key: "ml", header: t.accounts.colMl, align: "right", sortKey: "ml_score", cell: (a) => (a.ml_score == null ? <span className="text-ink-3">—</span> : <span className="tabular">{a.ml_score.toFixed(2)}</span>) },
    { key: "level", header: t.accounts.colLevel, cell: (a) => <RiskBadge level={a.risk_level} /> },
    { key: "type", header: t.accounts.colType, cell: (a) => <span className="text-ink-2">{titleCase(a.account_type)} · {titleCase(a.account_status)}</span> },
    { key: "tx", header: t.accounts.colTx, align: "right", sortKey: "transaction_count", cell: (a) => formatInt(a.transaction_count) },
    { key: "cp", header: t.accounts.colCp, align: "right", sortKey: "counterparties", cell: (a) => formatInt(a.counterparties) },
    { key: "in", header: t.accounts.colIn, align: "right", sortKey: "total_inflow", cell: (a) => formatAmount(a.total_inflow) },
    { key: "out", header: t.accounts.colOut, align: "right", sortKey: "total_outflow", cell: (a) => formatAmount(a.total_outflow) },
    {
      key: "flags",
      header: t.accounts.colFlags,
      className: "min-w-64",
      cell: (a) => (
        <ul className="flex flex-wrap gap-1">
          {a.flags.filter((f) => f !== "NO_STRONG_RULE_SIGNAL").map((f) => (
            <li key={f} className="rounded bg-surface-2 px-1.5 py-0.5 text-xs text-ink-2">{flagLabel(f, lang)}</li>
          ))}
          {a.flags.every((f) => f === "NO_STRONG_RULE_SIGNAL") && <li className="text-xs text-ink-3">{t.common.none}</li>}
        </ul>
      ),
    },
  ];

  const filtered = Boolean(search || level || flag);

  return (
    <>
      <PageHeader
        title={t.accounts.title}
        subtitle={t.accounts.subtitle}
      />
      <div className="space-y-4">
        <ScoreNotice />
        <Card>
          <form role="search" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => e.preventDefault()}>
            <Field label={t.accounts.searchLabel}>
              {(id) => (
                <TextInput
                  id={id}
                  type="search"
                  key={search}
                  defaultValue={search}
                  placeholder={t.accounts.searchPlaceholder}
                  onChange={(e) => {
                    const value = e.target.value;
                    if (timer.current) clearTimeout(timer.current);
                    timer.current = setTimeout(() => url.set({ search: value.trim() }), 350);
                  }}
                />
              )}
            </Field>
            <Field label={t.accounts.riskLevelLabel}>
              {(id) => (
                <Select id={id} value={level} onChange={(e) => url.set({ risk_level: e.target.value })}>
                  <option value="">{t.accounts.allLevels}</option>
                  <option value="HIGH">{t.risk.HIGH}</option>
                  <option value="MEDIUM">{t.risk.MEDIUM}</option>
                  <option value="LOW">{t.risk.LOW}</option>
                </Select>
              )}
            </Field>
            <Field label={t.accounts.patternLabel}>
              {(id) => (
                <Select id={id} value={flag} onChange={(e) => url.set({ flag: e.target.value })}>
                  <option value="">{t.accounts.anyPattern}</option>
                  {flagOptions.map((f) => <option key={f} value={f}>{flagLabel(f, lang)}</option>)}
                </Select>
              )}
            </Field>
            <div className="flex items-end">
              <Button onClick={() => url.set({ search: null, risk_level: null, flag: null, sort: null, order: null })} disabled={!filtered && sort === "risk_score" && order === "desc"}>
                {t.common.resetFilters}
              </Button>
            </div>
          </form>
        </Card>

        {selected.size > 0 && (
          <Card className="border-accent">
            {creating ? (
              <CreateCaseForm accountIds={[...selected]} onCancel={() => setCreating(false)} />
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="font-medium">{t.accounts.selectedCount(selected.size)}</p>
                <div className="flex gap-2">
                  <Button onClick={() => setSelected(new Set())}>{t.accounts.clearSelection}</Button>
                  <Button variant="primary" onClick={() => setCreating(true)}><FolderPlus size={15} aria-hidden="true" /> {t.accounts.startCase}</Button>
                </div>
              </div>
            )}
          </Card>
        )}

        {error != null ? (
          <ErrorState error={error} onRetry={reload} />
        ) : !data ? (
          <LoadingBlock rows={8} label={t.accounts.loading} />
        ) : data.items.length === 0 ? (
          <EmptyState title={t.accounts.emptyFilteredTitle} action={filtered ? <Button onClick={() => url.set({ search: null, risk_level: null, flag: null })}>{t.common.clearFilters}</Button> : undefined}>
            {filtered ? t.accounts.emptyFilteredBody : t.accounts.emptyAllBody}
          </EmptyState>
        ) : (
          <>
            <DataTable
              caption={t.accounts.title}
              columns={columns}
              rows={data.items}
              rowKey={(a) => a.account_id}
              sort={{ key: sort, order }}
              onSort={onSort}
              busy={loading}
            />
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={(p) => url.set({ page: p }, { resetPage: false })} noun="accounts" />
          </>
        )}
      </div>
    </>
  );
}
