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
import { useI18n } from "@/lib/i18n/useLang";
import { flagLabel } from "@/lib/labels";

export function TopAccounts({ refreshKey = 0 }: { refreshKey?: number }) {
  const { lang, t } = useI18n();
  const { data, error, reload } = useApi(`top-accounts:${refreshKey}`, (signal) =>
    api.accounts({ sort: "risk_score", order: "desc", page_size: 8 }, { signal }),
  );
  const columns: Column<Account>[] = [
    { key: "id", header: t.dashboard.topColAccount, cell: (a) => <AccountLink id={a.account_id} /> },
    { key: "score", header: t.dashboard.topColScore, cell: (a) => <RiskScore score={a.risk_score} level={a.risk_level} /> },
    { key: "level", header: t.dashboard.topColLevel, cell: (a) => <RiskBadge level={a.risk_level} /> },
    { key: "tx", header: t.dashboard.topColTx, align: "right", cell: (a) => formatInt(a.transaction_count) },
    {
      key: "flags",
      header: t.dashboard.topColFlags,
      cell: (a) => <span className="text-ink-2">{a.flags.slice(0, 2).map((f) => flagLabel(f, lang)).join(", ") || "—"}</span>,
    },
  ];
  return (
    <Card
      title={t.dashboard.topTitle}
      description={t.dashboard.topDesc}
      action={<Link href="/accounts" className="text-sm text-accent hover:underline">{t.dashboard.topAll}</Link>}
    >
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock label={t.common.loading} />
      ) : data.items.length === 0 ? (
        <EmptyState title={t.dashboard.topEmpty} />
      ) : (
        <DataTable caption={t.dashboard.topTitle} columns={columns} rows={data.items} rowKey={(a) => a.account_id} />
      )}
    </Card>
  );
}
