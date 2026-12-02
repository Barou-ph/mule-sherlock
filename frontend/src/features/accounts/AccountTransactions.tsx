"use client";

import { ArrowDownLeft, ArrowUpRight, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Segmented } from "@/components/ui/Form";
import { Popover } from "@/components/ui/Popover";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/States";
import { DataTable, Pagination, type Column, type SortState } from "@/components/ui/Table";
import { AccountLink } from "@/features/accounts/AccountLink";
import { CasePicker } from "@/features/investigations/CasePicker";
import { api, type TransactionQuery } from "@/lib/api/endpoints";
import type { Transaction } from "@/lib/api/schemas";
import { counterpartyOf, directionOf } from "@/lib/activity";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDateTime, formatInt, titleCase } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";

type View = "all" | "in" | "out";
const PAGE_SIZE = 15;

export function AccountTransactions({
  accountId,
  counterparty,
  onCounterparty,
}: {
  accountId: string;
  counterparty: string | null;
  onCounterparty: (id: string | null) => void;
}) {
  const { t } = useI18n();
  const [view, setView] = useState<View>("all");
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<SortState>({ key: "timestamp", order: "desc" });

  const query: TransactionQuery = { sort: sort.key as "timestamp" | "amount", order: sort.order, page, page_size: PAGE_SIZE };
  if (view === "all") {
    query.account_id = accountId;
    if (counterparty) query.counterparty_id = counterparty;
  } else if (view === "in") {
    query.destination_account_id = accountId;
    if (counterparty) query.source_account_id = counterparty;
  } else {
    query.source_account_id = accountId;
    if (counterparty) query.destination_account_id = counterparty;
  }

  const { data, error, loading, reload } = useApi(`acct-tx:${JSON.stringify(query)}`, (signal) => api.transactions(query, { signal }));

  const columns: Column<Transaction>[] = [
    { key: "ts", header: t.accountTx.colWhen, sortKey: "timestamp", cell: (tx) => <span className="whitespace-nowrap">{formatDateTime(tx.timestamp)}</span> },
    {
      key: "dir",
      header: t.accountTx.colDir,
      cell: (tx) =>
        directionOf(tx, accountId) === "in" ? (
          <span className="inline-flex items-center gap-1 text-ink-2"><ArrowDownLeft size={14} aria-hidden="true" /> {t.accountTx.dirIn}</span>
        ) : (
          <span className="inline-flex items-center gap-1 text-ink-2"><ArrowUpRight size={14} aria-hidden="true" /> {t.accountTx.dirOut}</span>
        ),
    },
    { key: "cp", header: t.accountTx.colCp, cell: (tx) => <AccountLink id={counterpartyOf(tx, accountId)} /> },
    { key: "amt", header: t.accountTx.colAmt, align: "right", sortKey: "amount", cell: (tx) => <>{formatAmount(tx.amount)} <span className="text-ink-3">{tx.currency}</span></> },
    { key: "type", header: t.accountTx.colType, cell: (tx) => titleCase(tx.transaction_type) },
    { key: "chan", header: t.accountTx.colChan, cell: (tx) => (tx.transaction_channel ? titleCase(tx.transaction_channel) : "—") },
    { key: "id", header: t.accountTx.colId, cell: (tx) => <span className="font-mono text-xs text-ink-2">{tx.transaction_id}</span> },
    {
      key: "ev",
      header: t.accountTx.colEv,
      cell: (tx) => (
        <Popover label={t.accountTx.addToCase}>
          <CasePicker
            actionLabel={t.accountTx.addAsEvidence}
            allowNew={false}
            newCaseAccounts={[accountId]}
            newCaseTitle=""
            onAdd={async (caseId) => {
              await api.addEvidence(caseId, { kind: "transaction", transaction_ids: [tx.transaction_id] });
            }}
          />
        </Popover>
      ),
    },
  ];

  return (
    <Card
      title={t.accountTx.title}
      description={t.accountTx.desc}
      action={
        <Segmented
          label={t.accountTx.dirLabel}
          value={view}
          onChange={(v) => { setView(v); setPage(1); }}
          options={[{ value: "all", label: t.accountTx.dirAll }, { value: "in", label: t.accountTx.dirIn }, { value: "out", label: t.accountTx.dirOut }]}
        />
      }
    >
      {counterparty && (
        <p className="mb-3 flex flex-wrap items-center gap-2 text-sm">
          {t.accountTx.onlyWith} <AccountLink id={counterparty} />
          <Button size="sm" variant="ghost" onClick={() => { onCounterparty(null); setPage(1); }}><X size={14} aria-hidden="true" /> {t.accountTx.showAll}</Button>
        </p>
      )}
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={6} label={t.accountTx.loading} />
      ) : data.items.length === 0 ? (
        <EmptyState title={t.accountTx.empty} />
      ) : (
        <>
          <DataTable
            caption={`${t.accountTx.title} ${accountId}`}
            columns={columns}
            rows={data.items}
            rowKey={(tx) => tx.transaction_id}
            sort={sort}
            onSort={(key) => { setSort((s) => ({ key, order: s.key === key && s.order === "desc" ? "asc" : "desc" })); setPage(1); }}
            busy={loading}
          />
          <p className="mt-2 text-sm text-ink-2 tabular">{t.accountTx.totalInView(formatAmount(data.total_amount), formatInt(data.total))}</p>
          <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} noun="transactions" />
        </>
      )}
    </Card>
  );
}
