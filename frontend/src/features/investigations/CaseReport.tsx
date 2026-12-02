"use client";

"use client";

import { Download, Printer } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { RiskBadge } from "@/components/ui/Risk";
import { Notice } from "@/components/ui/States";
import { AccountLink } from "@/features/accounts/AccountLink";
import type { CaseBrief } from "@/lib/api/schemas";
import { formatAmount, formatDateTime, formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { caseStatusLabel, flagLabel } from "@/lib/labels";
import { buildReportHtml, downloadFile } from "@/lib/report";

export function CaseReport({ brief }: { brief: CaseBrief }) {
  const { lang, t } = useI18n();
  const c = brief.investigation;
  const base = c.id.toLowerCase();
  return (
    <Card
      title={t.caseReport.title}
      description={t.caseReport.desc(formatDateTime(brief.generated_at))}
      action={
        <div className="no-print flex flex-wrap gap-2">
          <Button size="sm" onClick={() => downloadFile(`${base}-report.html`, buildReportHtml(brief, lang), "text/html")}><Download size={14} aria-hidden="true" /> HTML</Button>
          <Button size="sm" onClick={() => downloadFile(`${base}-report.json`, JSON.stringify(brief, null, 2), "application/json")}><Download size={14} aria-hidden="true" /> JSON</Button>
          <Button size="sm" onClick={() => window.print()}><Printer size={14} aria-hidden="true" /> {t.caseReport.printPdf}</Button>
        </div>
      }
    >
      <div className="space-y-5">
        {!brief.dataset_matches_case && (
          <Notice tone="warning" title={t.caseReport.diffDatasetTitle}>
            {t.caseReport.diffDatasetBody(c.data_source, brief.current_data_source)}
          </Notice>
        )}
        <Notice title={t.caseReport.humanReview}>
          <ul className="list-disc pl-5">{brief.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Notice>
        <div>
          <h3 className="text-xl font-semibold">{c.title}</h3>
          <p className="text-sm text-ink-2">{c.id} · {caseStatusLabel(c.status, lang)} · {t.caseWorkspace.opened} {formatDateTime(c.created_at)}</p>
          {c.description && <p className="mt-2">{c.description}</p>}
        </div>

        <section>
          <h3 className="text-lg font-semibold">{t.caseReport.accountsHeading}</h3>
          {brief.accounts.length === 0 ? <p className="text-ink-2">{t.caseReport.noAccounts}</p> : (
            <ul className="mt-2 space-y-3">
              {brief.accounts.map(({ account, report }) => (
                <li key={account.account_id} className="rounded-lg border border-line p-3">
                  <p className="flex flex-wrap items-center gap-2"><AccountLink id={account.account_id} /> <RiskBadge level={report.risk_level} /> <span className="tabular text-sm text-ink-2">{t.common.scoreOf100(report.risk_score)}</span></p>
                  <p className="mt-1 text-sm text-ink-2">{report.executive_summary}</p>
                  <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm">
                    {report.findings.map((f) => <li key={f.code}><strong>{flagLabel(f.code, lang)}</strong> ({f.severity}): {f.description}</li>)}
                  </ul>
                  <p className="tabular mt-2 text-xs text-ink-3">{t.caseReport.accSummary(formatInt(account.transaction_count), formatInt(account.counterparties), formatAmount(account.total_inflow), formatAmount(account.total_outflow))}</p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h3 className="text-lg font-semibold">{t.caseReport.evidenceHeading}</h3>
          {brief.evidence.length === 0 ? <p className="text-ink-2">{t.caseReport.noEvidence}</p> : (
            <ul className="mt-2 space-y-3">
              {brief.evidence.map((ev) => (
                <li key={ev.evidence_id} className="rounded-lg border border-line p-3">
                  <p className="font-medium">{ev.evidence_id} · {ev.kind === "path" ? t.caseReport.pathType : t.caseReport.txType}</p>
                  {ev.note && <p className="text-sm text-ink-2">{ev.note}</p>}
                  {ev.missing_transaction_ids.length > 0 && <p className="text-sm text-medium">{t.caseWorkspace.missingTx(ev.missing_transaction_ids.join(", "))}</p>}
                  <ul className="mt-2 space-y-0.5 text-sm">
                    {ev.transactions.map((tx) => (
                      <li key={tx.transaction_id} className="tabular">{formatDateTime(tx.timestamp)} · {tx.source_account_id} → {tx.destination_account_id} · {formatAmount(tx.amount)} {tx.currency} · <span className="font-mono text-xs text-ink-3">{tx.transaction_id}</span></li>
                    ))}
                  </ul>
                  {ev.kind === "path" && <p className="mt-2 text-xs text-ink-3">{t.caseReport.pathShortCaveat}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h3 className="text-lg font-semibold">{t.caseReport.notesHeading}</h3>
          {brief.notes.length === 0 ? <p className="text-ink-2">{t.caseReport.noNotes}</p> : (
            <ul className="mt-2 space-y-2">{brief.notes.map((n) => <li key={n.id} className="text-sm"><span className="text-xs text-ink-3">{formatDateTime(n.created_at)}</span><br /><span className="whitespace-pre-wrap">{n.body}</span></li>)}</ul>
          )}
        </section>
      </div>
    </Card>
  );
}
