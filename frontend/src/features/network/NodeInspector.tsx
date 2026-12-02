"use client";

import Link from "next/link";
import { Button, LinkButton } from "@/components/ui/Button";
import { Popover } from "@/components/ui/Popover";
import { RiskBadge } from "@/components/ui/Risk";
import { CasePicker } from "@/features/investigations/CasePicker";
import { api } from "@/lib/api/endpoints";
import type { NetworkNode } from "@/lib/api/schemas";
import { formatInt, titleCase } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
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
  const { lang, t } = useI18n();
  const flags = node.flags.filter((f) => f !== "NO_STRONG_RULE_SIGNAL");
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Link href={`/accounts/${encodeURIComponent(node.id)}`} className="font-mono text-base font-semibold text-accent hover:underline">{node.id}</Link>
        <RiskBadge level={node.risk_level} />
      </div>
      <dl className="grid grid-cols-2 gap-2 text-sm">
        <div><dt className="text-ink-2">{t.nodeInspector.riskScore}</dt><dd className="tabular font-medium">{node.risk_score} / 100</dd></div>
        <div><dt className="text-ink-2">{t.nodeInspector.tx}</dt><dd className="tabular font-medium">{formatInt(node.transaction_count)}</dd></div>
        <div><dt className="text-ink-2">{t.nodeInspector.type}</dt><dd className="font-medium">{titleCase(node.account_type)}</dd></div>
        <div><dt className="text-ink-2">{t.nodeInspector.status}</dt><dd className="font-medium">{titleCase(node.account_status)}</dd></div>
      </dl>
      <div>
        <p className="text-sm text-ink-2">{t.nodeInspector.patterns}</p>
        {flags.length ? (
          <ul className="mt-1 flex flex-wrap gap-1">{flags.map((f) => <li key={f} className="rounded bg-surface-2 px-1.5 py-0.5 text-xs">{flagLabel(f, lang)}</li>)}</ul>
        ) : (
          <p className="text-sm">{t.common.none}</p>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        <LinkButton size="sm" variant="primary" href={`/accounts/${encodeURIComponent(node.id)}`}>{t.nodeInspector.openFile}</LinkButton>
        {!node.is_focus && <Button size="sm" onClick={() => onFocus(node.id)}>{t.nodeInspector.exploreNet}</Button>}
        <Button size="sm" onClick={() => onPathStart(node.id)}>{t.nodeInspector.pathStart}</Button>
        <Button size="sm" onClick={() => onPathEnd(node.id)}>{t.nodeInspector.pathEnd}</Button>
        <Popover label={t.nodeInspector.addToCase} align="left">
          <CasePicker
            actionLabel={t.nodeInspector.addAccount}
            newCaseAccounts={[node.id]}
            newCaseTitle={t.accountDetail.reviewPrefix(node.id)}
            onAdd={async (caseId) => { await api.addCaseAccount(caseId, node.id); }}
          />
        </Popover>
      </div>
    </div>
  );
}
