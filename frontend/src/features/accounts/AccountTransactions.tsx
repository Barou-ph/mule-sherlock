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
    { key: "ts", header: "When (UTC)", sortKey: "timestamp", cell: (t) => <span className="whitespace-nowrap">{formatDateTime(t.timestamp)}</span> },
    {
      key: "dir",
      header: "Direction",
      cell: (t) =>
        directionOf(t, accountId) === "in" ? (
          <span className="inline-flex items-center gap-1 text-ink-2"><ArrowDownLeft size={14} aria-hidden="true" /> Received</span>
        ) : (
          <span className="inline-flex items-center gap-1 text-ink-2"><ArrowUpRight size={14} aria-hidden="true" /> Sent</span>
        ),
    },
    { key: "cp", header: "Counterparty", cell: (t) => <AccountLink id={counterpartyOf(t, accountId)} /> },
    { key: "amt", header: "Amount", align: "right", sortKey: "amount", cell: (t) => <>{formatAmount(t.amount)} <span className="text-ink-3">{t.currency}</span></> },
    { key: "type", header: "Type", cell: (t) => titleCase(t.transaction_type) },
    { key: "chan", header: "Channel", cell: (t) => (t.transaction_channel ? titleCase(t.transaction_channel) : "—") },
    { key: "id", header: "Transaction id", cell: (t) => <span className="font-mono text-xs text-ink-2">{t.transaction_id}</span> },
    {
      key: "ev",
      header: "Evidence",
      cell: (t) => (
        <Popover label="Add to case">
          <CasePicker
            actionLabel="Add as evidence"
            allowNew={false}
            newCaseAccounts={[accountId]}
            newCaseTitle=""
            onAdd={async (caseId) => {
              await api.addEvidence(caseId, { kind: "transaction", transaction_ids: [t.transaction_id] });
            }}
          />
        </Popover>
      ),
    },
  ];

  return (
    <Card
      title="Transactions"
      description="Every completed transaction this account sent or received. Add the ones that matter to a case as evidence."
      action={
        <Segmented
          label="Direction"
          value={view}
          onChange={(v) => { setView(v); setPage(1); }}
          options={[{ value: "all", label: "All" }, { value: "in", label: "Received" }, { value: "out", label: "Sent" }]}
        />
      }
    >
      {counterparty && (
        <p className="mb-3 flex flex-wrap items-center gap-2 text-sm">
          Only transactions with <AccountLink id={counterparty} />
          <Button size="sm" variant="ghost" onClick={() => { onCounterparty(null); setPage(1); }}><X size={14} aria-hidden="true" /> Show all</Button>
        </p>
      )}
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={6} label="Loading transactions" />
      ) : data.items.length === 0 ? (
        <EmptyState title="No transactions in this view" />
      ) : (
        <>
          <DataTable
            caption={`Transactions of ${accountId}`}
            columns={columns}
            rows={data.items}
            rowKey={(t) => t.transaction_id}
            sort={sort}
            onSort={(key) => { setSort((s) => ({ key, order: s.key === key && s.order === "desc" ? "asc" : "desc" })); setPage(1); }}
            busy={loading}
          />
          <p className="mt-2 text-sm text-ink-2 tabular">Total in this view: {formatAmount(data.total_amount)} across {formatInt(data.total)} transactions.</p>
          <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} noun="transactions" />
        </>
      )}
    </Card>
  );
}
