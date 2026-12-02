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
import { useI18n } from "@/lib/i18n/useLang";

const DIRECTION_ICONS = {
  sent: ArrowRight,
  received: ArrowLeft,
  both: ArrowLeftRight,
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
  const { t } = useI18n();
  const dirLabel = {
    sent: t.connectedAccounts.dirSent,
    received: t.connectedAccounts.dirReceived,
    both: t.connectedAccounts.dirBoth,
  };
  const shown = connections.slice(0, limit);
  const columns: Column<Connection>[] = [
    { key: "id", header: t.connectedAccounts.colAccount, cell: (c) => <AccountLink id={c.accountId} /> },
    {
      key: "risk",
      header: t.connectedAccounts.colRisk,
      cell: (c) => {
        const node = nodes.get(c.accountId);
        return node ? <RiskBadge level={node.risk_level} /> : <span className="text-ink-3">{t.connectedAccounts.notInView}</span>;
      },
    },
    ...(directionKnown
      ? [{
          key: "dir",
          header: t.connectedAccounts.colFlow,
          cell: (c: Connection) => {
            const Icon = DIRECTION_ICONS[c.direction];
            return <span className="inline-flex items-center gap-1.5 text-ink-2"><Icon size={14} aria-hidden="true" /> {dirLabel[c.direction]}</span>;
          },
        } satisfies Column<Connection>]
      : []),
    { key: "n", header: t.connectedAccounts.colTx, align: "right" as const, cell: (c) => formatInt(c.transactionCount) },
    { key: "sent", header: t.connectedAccounts.colSent, align: "right" as const, cell: (c) => formatAmount(c.amountSent) },
    { key: "recv", header: t.connectedAccounts.colRecv, align: "right" as const, cell: (c) => formatAmount(c.amountReceived) },
    { key: "span", header: t.connectedAccounts.colSpan, cell: (c) => <span className="whitespace-nowrap text-ink-2">{formatDate(c.firstAt)} – {formatDate(c.lastAt)}</span> },
    { key: "act", header: "", cell: (c) => <Button size="sm" variant="ghost" onClick={() => onShowTransactions(c.accountId)}>{t.connectedAccounts.showTx}</Button> },
  ];
  return (
    <Card title={t.connectedAccounts.title} description={t.connectedAccounts.desc(formatInt(connections.length))}>
      {connections.length === 0 ? (
        <EmptyState title={t.connectedAccounts.empty} />
      ) : (
        <>
          <DataTable caption={t.connectedAccounts.title} columns={columns} rows={shown} rowKey={(c) => c.accountId} />
          {connections.length > limit && <p className="mt-2 text-sm text-ink-2">{t.connectedAccounts.truncated(limit, formatInt(connections.length))}</p>}
        </>
      )}
    </Card>
  );
}
