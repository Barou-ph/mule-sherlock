"use client";

import { useState } from "react";
import { Popover } from "@/components/ui/Popover";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/States";
import { DataTable, Pagination, type Column } from "@/components/ui/Table";
import { AccountLink } from "@/features/accounts/AccountLink";
import { CasePicker } from "@/features/investigations/CasePicker";
import { api, type TransactionQuery } from "@/lib/api/endpoints";
import type { NetworkEdge, Transaction } from "@/lib/api/schemas";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDateTime, formatInt } from "@/lib/format";

/** The real transactions behind one drawn edge. */
export function EdgeInspector({ edge, directed }: { edge: NetworkEdge; directed: boolean }) {
  const [page, setPage] = useState(1);
  const query: TransactionQuery = directed
    ? { source_account_id: edge.source, destination_account_id: edge.target }
    : { account_id: edge.source, counterparty_id: edge.target };
  const full: TransactionQuery = { ...query, sort: "timestamp", order: "asc", page, page_size: 8 };
  const { data, error, reload, loading } = useApi(`edge-tx:${JSON.stringify(full)}`, (signal) => api.transactions(full, { signal }));

  const columns: Column<Transaction>[] = [
    { key: "ts", header: "When (UTC)", cell: (t) => <span className="whitespace-nowrap">{formatDateTime(t.timestamp)}</span> },
    { key: "amt", header: "Amount", align: "right", cell: (t) => formatAmount(t.amount) },
    { key: "id", header: "Transaction", cell: (t) => <span className="font-mono text-xs text-ink-2">{t.transaction_id}</span> },
    {
      key: "ev",
      header: "",
      cell: (t) => (
        <Popover label="Evidence" align="left">
          <CasePicker
            actionLabel="Add as evidence"
            allowNew={false}
            newCaseAccounts={[]}
            newCaseTitle=""
            onAdd={async (caseId) => { await api.addEvidence(caseId, { kind: "transaction", transaction_ids: [t.transaction_id] }); }}
          />
        </Popover>
      ),
    },
  ];

  return (
    <div className="space-y-3">
      <p className="flex flex-wrap items-center gap-1.5 text-sm">
        <AccountLink id={edge.source} />
        <span aria-label={directed ? "sent to" : "and"}>{directed ? "→" : "↔"}</span>
        <AccountLink id={edge.target} />
      </p>
      <dl className="grid grid-cols-2 gap-2 text-sm">
        <div><dt className="text-ink-2">Transactions</dt><dd className="tabular font-medium">{formatInt(edge.transaction_count)}</dd></div>
        <div><dt className="text-ink-2">Total amount</dt><dd className="tabular font-medium">{formatAmount(edge.amount)}</dd></div>
        <div><dt className="text-ink-2">First</dt><dd className="font-medium">{formatDateTime(edge.first_timestamp)}</dd></div>
        <div><dt className="text-ink-2">Last</dt><dd className="font-medium">{formatDateTime(edge.last_timestamp)}</dd></div>
      </dl>
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={3} label="Loading transactions" />
      ) : data.items.length === 0 ? (
        <EmptyState title="No transactions found" />
      ) : (
        <>
          <DataTable caption="Transactions behind the selected edge" columns={columns} rows={data.items} rowKey={(t) => t.transaction_id} busy={loading} />
          <Pagination page={page} pageSize={8} total={data.total} onPage={setPage} noun="transactions" />
        </>
      )}
    </div>
  );
}
