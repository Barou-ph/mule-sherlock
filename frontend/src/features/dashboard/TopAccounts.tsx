"use client";

import Link from "next/link";
import { Card } from "@/components/ui/Card";
import { RiskBadge, RiskScore } from "@/components/ui/Risk";
import { DataTable, type Column } from "@/components/ui/Table";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/States";
import { AccountLink } from "@/features/accounts/AccountLink";
import type { Account } from "@/lib/api/schemas";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatInt } from "@/lib/format";
import { flagLabel } from "@/lib/labels";

const COLUMNS: Column<Account>[] = [
  { key: "id", header: "Account", cell: (a) => <AccountLink id={a.account_id} /> },
  { key: "score", header: "Risk score", cell: (a) => <RiskScore score={a.risk_score} level={a.risk_level} /> },
  { key: "level", header: "Level", cell: (a) => <RiskBadge level={a.risk_level} /> },
  { key: "tx", header: "Transactions", align: "right", cell: (a) => formatInt(a.transaction_count) },
  {
    key: "flags",
    header: "Top patterns",
    cell: (a) => <span className="text-ink-2">{a.flags.slice(0, 2).map(flagLabel).join(", ") || "—"}</span>,
  },
];

export function TopAccounts() {
  const { data, error, reload } = useApi("top-accounts", (signal) =>
    api.accounts({ sort: "risk_score", order: "desc", page_size: 8 }, { signal }),
  );
  return (
    <Card
      title="Highest review priority"
      description="The accounts with the highest rule-based scores."
      action={<Link href="/accounts" className="text-sm text-accent hover:underline">All accounts</Link>}
    >
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock label="Loading accounts" />
      ) : data.items.length === 0 ? (
        <EmptyState title="No accounts" />
      ) : (
        <DataTable caption="Top accounts by risk score" columns={COLUMNS} rows={data.items} rowKey={(a) => a.account_id} />
      )}
    </Card>
  );
}
