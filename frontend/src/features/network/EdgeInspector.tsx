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
import { useI18n } from "@/lib/i18n/useLang";

/** The real transactions behind one drawn edge. */
export function EdgeInspector({ edge, directed }: { edge: NetworkEdge; directed: boolean }) {
  const { t } = useI18n();
  const [page, setPage] = useState(1);
  const query: TransactionQuery = directed
    ? { source_account_id: edge.source, destination_account_id: edge.target }
    : { account_id: edge.source, counterparty_id: edge.target };
  const full: TransactionQuery = { ...query, sort: "timestamp", order: "asc", page, page_size: 8 };
  const { data, error, reload, loading } = useApi(`edge-tx:${JSON.stringify(full)}`, (signal) => api.transactions(full, { signal }));

  const columns: Column<Transaction>[] = [
    { key: "ts", header: t.edgeInspector.colWhen, cell: (tx) => <span className="whitespace-nowrap">{formatDateTime(tx.timestamp)}</span> },
    { key: "amt", header: t.edgeInspector.colAmt, align: "right", cell: (tx) => formatAmount(tx.amount) },
    { key: "id", header: t.edgeInspector.colId, cell: (tx) => <span className="font-mono text-xs text-ink-2">{tx.transaction_id}</span> },
    {
      key: "ev",
      header: "",
      cell: (tx) => (
        <Popover label={t.edgeInspector.evidenceBtn} align="left">
          <CasePicker
            actionLabel={t.edgeInspector.addEvidence}
            allowNew={false}
            newCaseAccounts={[]}
            newCaseTitle=""
            onAdd={async (caseId) => { await api.addEvidence(caseId, { kind: "transaction", transaction_ids: [tx.transaction_id] }); }}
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
        <div><dt className="text-ink-2">{t.edgeInspector.tx}</dt><dd className="tabular font-medium">{formatInt(edge.transaction_count)}</dd></div>
        <div><dt className="text-ink-2">{t.edgeInspector.totalAmount}</dt><dd className="tabular font-medium">{formatAmount(edge.amount)}</dd></div>
        <div><dt className="text-ink-2">{t.edgeInspector.first}</dt><dd className="font-medium">{formatDateTime(edge.first_timestamp)}</dd></div>
        <div><dt className="text-ink-2">{t.edgeInspector.last}</dt><dd className="font-medium">{formatDateTime(edge.last_timestamp)}</dd></div>
      </dl>
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={3} label={t.edgeInspector.loading} />
      ) : data.items.length === 0 ? (
        <EmptyState title={t.edgeInspector.empty} />
      ) : (
        <>
          <DataTable caption={t.edgeInspector.tx} columns={columns} rows={data.items} rowKey={(tx) => tx.transaction_id} busy={loading} />
          <Pagination page={page} pageSize={8} total={data.total} onPage={setPage} noun="transactions" />
        </>
      )}
    </div>
  );
}
