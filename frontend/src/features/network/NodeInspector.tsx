"use client";

import Link from "next/link";
import { Button, LinkButton } from "@/components/ui/Button";
import { Popover } from "@/components/ui/Popover";
import { RiskBadge } from "@/components/ui/Risk";
import { CasePicker } from "@/features/investigations/CasePicker";
import { api } from "@/lib/api/endpoints";
import type { NetworkNode } from "@/lib/api/schemas";
import { formatInt, titleCase } from "@/lib/format";
import { flagLabel } from "@/lib/labels";

export function NodeInspector({
  node,
  onFocus,
  onPathStart,
  onPathEnd,
}: {
  node: NetworkNode;
  onFocus: (id: string) => void;
  onPathStart: (id: string) => void;
  onPathEnd: (id: string) => void;
}) {
  const flags = node.flags.filter((f) => f !== "NO_STRONG_RULE_SIGNAL");
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Link href={`/accounts/${encodeURIComponent(node.id)}`} className="font-mono text-base font-semibold text-accent hover:underline">{node.id}</Link>
        <RiskBadge level={node.risk_level} />
      </div>
      <dl className="grid grid-cols-2 gap-2 text-sm">
        <div><dt className="text-ink-2">Risk score</dt><dd className="tabular font-medium">{node.risk_score} of 100</dd></div>
        <div><dt className="text-ink-2">Transactions</dt><dd className="tabular font-medium">{formatInt(node.transaction_count)}</dd></div>
        <div><dt className="text-ink-2">Type</dt><dd className="font-medium">{titleCase(node.account_type)}</dd></div>
        <div><dt className="text-ink-2">Status</dt><dd className="font-medium">{titleCase(node.account_status)}</dd></div>
      </dl>
      <div>
        <p className="text-sm text-ink-2">Triggered patterns</p>
        {flags.length ? (
          <ul className="mt-1 flex flex-wrap gap-1">{flags.map((f) => <li key={f} className="rounded bg-surface-2 px-1.5 py-0.5 text-xs">{flagLabel(f)}</li>)}</ul>
        ) : (
          <p className="text-sm">None</p>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        <LinkButton size="sm" variant="primary" href={`/accounts/${encodeURIComponent(node.id)}`}>Open account file</LinkButton>
        {!node.is_focus && <Button size="sm" onClick={() => onFocus(node.id)}>Explore its network</Button>}
        <Button size="sm" onClick={() => onPathStart(node.id)}>Use as path start</Button>
        <Button size="sm" onClick={() => onPathEnd(node.id)}>Use as path end</Button>
        <Popover label="Add to case" align="left">
          <CasePicker
            actionLabel="Add account"
            newCaseAccounts={[node.id]}
            newCaseTitle={`Review ${node.id}`}
            onAdd={async (caseId) => { await api.addCaseAccount(caseId, node.id); }}
          />
        </Popover>
      </div>
    </div>
  );
}
