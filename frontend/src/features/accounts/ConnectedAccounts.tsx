"use client";

import { ArrowLeftRight, ArrowRight, ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { RiskBadge } from "@/components/ui/Risk";
import { EmptyState } from "@/components/ui/States";
import { DataTable, type Column } from "@/components/ui/Table";
import { AccountLink } from "@/features/accounts/AccountLink";
import type { NetworkNode } from "@/lib/api/schemas";
import type { Connection } from "@/lib/activity";
import { formatAmount, formatDate, formatInt } from "@/lib/format";

const DIRECTION = {
  sent: { label: "Sent to", Icon: ArrowRight },
  received: { label: "Received from", Icon: ArrowLeft },
  both: { label: "Both ways", Icon: ArrowLeftRight },
} as const;

export function ConnectedAccounts({
  connections,
  nodes,
  directionKnown,
  onShowTransactions,
  limit = 25,
}: {
  connections: Connection[];
  nodes: Map<string, NetworkNode>;
  directionKnown: boolean;
  onShowTransactions: (id: string) => void;
  limit?: number;
}) {
  const shown = connections.slice(0, limit);
  const columns: Column<Connection>[] = [
    { key: "id", header: "Connected account", cell: (c) => <AccountLink id={c.accountId} /> },
    {
      key: "risk",
      header: "Risk level",
      cell: (c) => {
        const node = nodes.get(c.accountId);
        return node ? <RiskBadge level={node.risk_level} /> : <span className="text-ink-3">Not in view</span>;
      },
    },
    ...(directionKnown
      ? [{
          key: "dir",
          header: "Flow",
          cell: (c: Connection) => {
            const { label, Icon } = DIRECTION[c.direction];
            return <span className="inline-flex items-center gap-1.5 text-ink-2"><Icon size={14} aria-hidden="true" /> {label}</span>;
          },
        } satisfies Column<Connection>]
      : []),
    { key: "n", header: "Transactions", align: "right" as const, cell: (c) => formatInt(c.transactionCount) },
    { key: "sent", header: "Amount sent", align: "right" as const, cell: (c) => formatAmount(c.amountSent) },
    { key: "recv", header: "Amount received", align: "right" as const, cell: (c) => formatAmount(c.amountReceived) },
    { key: "span", header: "First to last", cell: (c) => <span className="whitespace-nowrap text-ink-2">{formatDate(c.firstAt)} – {formatDate(c.lastAt)}</span> },
    { key: "act", header: "", cell: (c) => <Button size="sm" variant="ghost" onClick={() => onShowTransactions(c.accountId)}>Show transactions</Button> },
  ];
  return (
    <Card title="Connected accounts" description={`${formatInt(connections.length)} account${connections.length === 1 ? "" : "s"} exchanged money with this one, most active first.`}>
      {connections.length === 0 ? (
        <EmptyState title="No connected accounts" />
      ) : (
        <>
          <DataTable caption="Accounts connected by transactions" columns={columns} rows={shown} rowKey={(c) => c.accountId} />
          {connections.length > limit && <p className="mt-2 text-sm text-ink-2">Showing the {limit} most active of {formatInt(connections.length)} connections.</p>}
        </>
      )}
    </Card>
  );
}
